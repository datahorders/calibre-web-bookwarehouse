# -*- coding: utf-8 -*-

#  This file is part of the Calibre-Web (https://github.com/janeczku/calibre-web)
#    Copyright (C) 2025 OzzieIsaacs
#
#  This program is free software: you can redistribute it and/or modify
#  it under the terms of the GNU General Public License as published by
#  the Free Software Foundation, either version 3 of the License, or
#  (at your option) any later version.
#
#  This program is distributed in the hope that it will be useful,
#  but WITHOUT ANY WARRANTY; without even the implied warranty of
#  MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
#  GNU General Public License for more details.
#
#  You should have received a copy of the GNU General Public License
#  along with this program. If not, see <http://www.gnu.org/licenses/>.

"""
OIDC Authentication Blueprint
Flask routes for OIDC login, callback, and logout
"""

from flask import Blueprint, request, redirect, url_for, flash, session as flask_session
from .cw_login import login_user, logout_user, login_required, current_user
from datetime import datetime, timezone, timedelta
from flask_babel import gettext as _

from . import logger, ub
from .redirect import is_safe_url
from .oidc.config import get_oidc_config, is_oidc_enabled
from .oidc.client import OIDCClient
from .oidc.user_provisioning import provision_user_from_oidc, unlink_oidc_account
from .oidc.token_manager import TokenManager
from .oidc.models import OIDCSession, OIDCAuditLog
from .oidc.webhooks import process_webhook

log = logger.create()

# Create blueprint with /oidc prefix
oidc = Blueprint('oidc', __name__, url_prefix='/oidc')


@oidc.route('/login')
def oidc_login():
    """Initiate OIDC authentication flow"""
    try:
        # Check if OIDC is enabled
        if not is_oidc_enabled():
            flash(_("OIDC authentication is not enabled"), category="error")
            return redirect(url_for('web.login'))

        # Get OIDC configuration
        oidc_config = get_oidc_config()
        if not oidc_config:
            flash(_("OIDC configuration not found"), category="error")
            return redirect(url_for('web.login'))

        # Validate configuration
        valid, errors = oidc_config.validate()
        if not valid:
            log.error(f"OIDC configuration invalid: {errors}")
            flash(_("OIDC configuration is invalid"), category="error")
            return redirect(url_for('web.login'))

        # Create OIDC client
        oidc_client = OIDCClient(oidc_config)

        # Generate PKCE parameters
        code_verifier, code_challenge = oidc_client.generate_pkce_pair()

        # Generate state and nonce
        state = oidc_client.generate_state()
        nonce = oidc_client.generate_nonce()

        # Store PKCE session
        oidc_session = OIDCSession()
        oidc_session.session_id = flask_session.get('_id', state)
        oidc_session.state = state
        oidc_session.nonce = nonce
        oidc_session.code_verifier = code_verifier
        oidc_session.code_challenge = code_challenge
        oidc_session.created_at = datetime.now(timezone.utc)
        oidc_session.expires_at = datetime.now(timezone.utc) + timedelta(minutes=10)
        # Validate redirect URL to prevent open redirect attacks (CWE-601)
        next_url = request.args.get('next') or url_for('web.index')
        if not is_safe_url(next_url):
            next_url = url_for('web.index')
        oidc_session.redirect_after_login = next_url

        ub.session.add(oidc_session)
        ub.session.commit()

        # Build authorization URL
        authorization_url = oidc_client.get_authorization_url(
            state=state,
            code_challenge=code_challenge,
            nonce=nonce
        )

        log.info("Redirecting to OIDC provider for authentication")
        return redirect(authorization_url)

    except Exception as e:
        log.error(f"Error initiating OIDC login: {e}")
        import traceback
        log.error(traceback.format_exc())
        flash(_("Failed to initiate OIDC login"), category="error")
        return redirect(url_for('web.login'))


@oidc.route('/callback')
def oidc_callback():
    """Handle OIDC callback after authentication"""
    try:
        # Get authorization code and state from query parameters
        code = request.args.get('code')
        state = request.args.get('state')
        error = request.args.get('error')

        # Check for errors from provider
        if error:
            error_description = request.args.get('error_description', error)
            log.error(f"OIDC provider returned error: {error_description}")
            flash(_("Authentication failed: %(error)s", error=error_description), category="error")
            return redirect(url_for('web.login'))

        if not code or not state:
            flash(_("Invalid callback parameters"), category="error")
            return redirect(url_for('web.login'))

        # Get OIDC configuration
        oidc_config = get_oidc_config()
        if not oidc_config:
            flash(_("OIDC configuration not found"), category="error")
            return redirect(url_for('web.login'))

        # Retrieve and validate OIDC session
        oidc_session_record = ub.session.query(OIDCSession).filter_by(
            state=state,
            used=False
        ).first()

        if not oidc_session_record:
            log.error("Invalid or expired OIDC session")
            flash(_("Invalid or expired authentication session"), category="error")
            return redirect(url_for('web.login'))

        # Check session expiration (handle timezone-naive datetimes from DB)
        expires_at = oidc_session_record.expires_at
        if expires_at.tzinfo is None:
            expires_at = expires_at.replace(tzinfo=timezone.utc)
        if datetime.now(timezone.utc) > expires_at:
            log.error("OIDC session expired")
            flash(_("Authentication session expired"), category="error")
            ub.session.delete(oidc_session_record)
            ub.session.commit()
            return redirect(url_for('web.login'))

        # Mark session as used
        oidc_session_record.used = True
        ub.session.commit()

        # Create OIDC client
        oidc_client = OIDCClient(oidc_config)

        # Exchange authorization code for tokens
        log.info("Exchanging authorization code for tokens")
        token_response = oidc_client.exchange_code_for_tokens(
            code=code,
            code_verifier=oidc_session_record.code_verifier
        )

        if not token_response:
            log.error("Failed to exchange authorization code for tokens")
            flash(_("Failed to obtain access tokens"), category="error")
            _log_audit_event(None, 'login', False, oidc_config.provider_name,
                           error_message="Token exchange failed",
                           ip_address=request.remote_addr,
                           user_agent=request.headers.get('User-Agent'))
            return redirect(url_for('web.login'))

        access_token = token_response.get('access_token')
        refresh_token = token_response.get('refresh_token')
        id_token = token_response.get('id_token')
        expires_in = token_response.get('expires_in')
        scope = token_response.get('scope')

        # Validate ID token
        if id_token:
            log.info("Validating ID token")
            id_token_claims = oidc_client.validate_id_token(
                id_token=id_token,
                nonce=oidc_session_record.nonce
            )

            if not id_token_claims:
                log.error("ID token validation failed")
                flash(_("Invalid ID token"), category="error")
                _log_audit_event(None, 'login', False, oidc_config.provider_name,
                               error_message="ID token validation failed",
                               ip_address=request.remote_addr,
                               user_agent=request.headers.get('User-Agent'))
                return redirect(url_for('web.login'))

        # Fetch user information
        log.info("Fetching user information")
        userinfo = oidc_client.fetch_userinfo(access_token)

        if not userinfo:
            log.error("Failed to fetch user information")
            flash(_("Failed to retrieve user information"), category="error")
            _log_audit_event(None, 'login', False, oidc_config.provider_name,
                           error_message="UserInfo fetch failed",
                           ip_address=request.remote_addr,
                           user_agent=request.headers.get('User-Agent'))
            return redirect(url_for('web.login'))

        # Provision or update user
        log.info("Provisioning user from OIDC")
        user, created, error = provision_user_from_oidc(userinfo, oidc_config)

        if error:
            log.error(f"Failed to provision user: {error}")
            flash(_("Failed to create/update user: %(error)s", error=error), category="error")
            _log_audit_event(None, 'provision', False, oidc_config.provider_name,
                           error_message=error,
                           ip_address=request.remote_addr,
                           user_agent=request.headers.get('User-Agent'))
            return redirect(url_for('web.login'))

        # Store tokens
        TokenManager.store_tokens(
            user_id=user.id,
            access_token=access_token,
            refresh_token=refresh_token,
            id_token=id_token,
            expires_in=expires_in,
            scope=scope,
            provider_name=oidc_config.provider_name
        )

        # Log in user
        login_user(user, remember=True)

        # Log successful login
        event_type = 'provision' if created else 'login'
        _log_audit_event(user.id, event_type, True, oidc_config.provider_name,
                       ip_address=request.remote_addr,
                       user_agent=request.headers.get('User-Agent'))

        log.info(f"User {user.name} logged in successfully via OIDC")

        if created:
            flash(_("Welcome! Your account has been created."), category="success")
        else:
            flash(_("Successfully logged in via OIDC"), category="success")

        # Redirect to original URL or home (validate again to prevent stored redirect attacks)
        redirect_url = oidc_session_record.redirect_after_login or url_for('web.index')
        if not is_safe_url(redirect_url):
            redirect_url = url_for('web.index')

        # Clean up session
        ub.session.delete(oidc_session_record)
        ub.session.commit()

        return redirect(redirect_url)

    except Exception as e:
        log.error(f"Error in OIDC callback: {e}")
        import traceback
        log.error(traceback.format_exc())
        flash(_("An error occurred during authentication"), category="error")
        return redirect(url_for('web.login'))


@oidc.route('/logout')
@login_required
def oidc_logout():
    """Logout user and end OIDC session"""
    try:
        user_id = current_user.id
        username = current_user.name

        # Check if user has OIDC enabled
        if not current_user.oidc_enabled:
            logout_user()
            return redirect(url_for('web.login'))

        # Get OIDC configuration
        oidc_config = get_oidc_config()

        # Get tokens
        tokens = TokenManager.get_tokens(user_id)
        id_token_hint = tokens.get('id_token') if tokens else None

        # Delete tokens
        TokenManager.delete_tokens(user_id)

        # Clean up expired OIDC sessions
        _cleanup_expired_sessions()

        # Logout user
        logout_user()

        # Log logout event
        if oidc_config:
            _log_audit_event(user_id, 'logout', True, oidc_config.provider_name,
                           ip_address=request.remote_addr,
                           user_agent=request.headers.get('User-Agent'))

        log.info(f"User {username} logged out via OIDC")

        # Get end session URL if available
        if oidc_config and oidc_config.end_session_endpoint:
            oidc_client = OIDCClient(oidc_config)
            end_session_url = oidc_client.get_end_session_url(
                id_token_hint=id_token_hint,
                post_logout_redirect_uri=oidc_config.post_logout_redirect_uri or url_for('web.login', _external=True)
            )

            if end_session_url:
                return redirect(end_session_url)

        flash(_("You have been logged out"), category="info")
        return redirect(url_for('web.login'))

    except Exception as e:
        log.error(f"Error during OIDC logout: {e}")
        logout_user()
        return redirect(url_for('web.login'))


@oidc.route('/webhook', methods=['POST'])
def oidc_webhook():
    """Handle WHMCS webhooks"""
    try:
        # Check if OIDC is enabled
        if not is_oidc_enabled():
            return {'success': False, 'error': 'OIDC not enabled'}, 403

        # Get OIDC configuration
        oidc_config = get_oidc_config()
        if not oidc_config or not oidc_config.webhook_enabled:
            return {'success': False, 'error': 'Webhooks not enabled'}, 403

        # Get webhook payload and signature
        payload = request.get_data()
        signature = request.headers.get('X-Webhook-Signature') or request.headers.get('X-Hub-Signature-256')

        if not signature:
            log.warning("Webhook received without signature")
            return {'success': False, 'error': 'Missing signature'}, 401

        # Process webhook
        success, message, status_code = process_webhook(payload, signature, oidc_config)

        return {'success': success, 'message': message}, status_code

    except Exception as e:
        log.error(f"Error processing webhook: {e}")
        import traceback
        log.error(traceback.format_exc())
        return {'success': False, 'error': str(e)}, 500


@oidc.route('/unlink', methods=['POST'])
@login_required
def oidc_unlink():
    """Unlink OIDC account from current user"""
    try:
        if not current_user.oidc_enabled:
            flash(_("No OIDC account linked"), category="error")
            return redirect(url_for('web.profile'))

        success, message = unlink_oidc_account(current_user.id)

        if success:
            flash(_("OIDC account unlinked successfully"), category="success")
            log.info(f"User {current_user.name} unlinked OIDC account")
        else:
            flash(_("Failed to unlink OIDC account: %(error)s", error=message), category="error")

        return redirect(url_for('web.profile'))

    except Exception as e:
        log.error(f"Error unlinking OIDC account: {e}")
        flash(_("An error occurred while unlinking account"), category="error")
        return redirect(url_for('web.profile'))


def _log_audit_event(user_id, event_type, success, provider_name, error_message=None, ip_address=None, user_agent=None):
    """Log audit event"""
    try:
        audit_log = OIDCAuditLog()
        audit_log.user_id = user_id
        audit_log.event_type = event_type
        audit_log.success = success
        audit_log.provider_name = provider_name
        audit_log.error_message = error_message
        audit_log.ip_address = ip_address
        audit_log.user_agent = user_agent

        ub.session.add(audit_log)
        ub.session.commit()

    except Exception as e:
        log.error(f"Failed to log audit event: {e}")


def _cleanup_expired_sessions():
    """Clean up expired OIDC sessions from database"""
    try:
        now = datetime.now(timezone.utc)
        # Delete sessions that are expired or used
        expired_sessions = ub.session.query(OIDCSession).filter(
            (OIDCSession.used == True) |
            (OIDCSession.expires_at < now)
        ).all()

        count = len(expired_sessions)
        for session in expired_sessions:
            ub.session.delete(session)

        if count > 0:
            ub.session.commit()
            log.info(f"Cleaned up {count} expired OIDC sessions")

    except Exception as e:
        log.error(f"Failed to cleanup expired sessions: {e}")
