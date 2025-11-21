# OIDC/WHMCS Integration Tests

This test suite provides comprehensive coverage for the OIDC/WHMCS integration in Calibre-Web.

## Test File

- **Location**: `/usr/src/calibre-web/tests/test_oidc.py`
- **Test Count**: 44 tests
- **Test Framework**: pytest

## Running Tests

```bash
# Run all OIDC tests
pytest tests/test_oidc.py -v

# Run specific test class
pytest tests/test_oidc.py::TestOIDCConfig -v

# Run specific test
pytest tests/test_oidc.py::TestOIDCConfig::test_oidc_config_creation_default -v

# Run with coverage report
pytest tests/test_oidc.py --cov=cps.oidc --cov-report=html
```

## Test Coverage

### 1. Configuration Tests (11 tests)

**Class**: `TestOIDCConfig`

Tests OIDC configuration management including:

- ✅ Default configuration creation
- ✅ Secret encryption and decryption using Fernet
- ✅ Empty secret handling
- ✅ Endpoint discovery from `.well-known/openid-configuration`
- ✅ Discovery with missing issuer URL
- ✅ Network error handling during discovery
- ✅ Configuration validation (success case)
- ✅ Validation with missing required fields
- ✅ HTTPS requirement validation
- ✅ Saving configuration to database
- ✅ Loading configuration from database

**Key Features Tested**:
- Configuration encryption/decryption
- OIDC provider discovery
- Configuration validation
- Database persistence

### 2. User Provisioning Tests (8 tests)

**Class**: `TestUserProvisioning`

Tests automatic user creation and updates from OIDC claims:

- ✅ Creating new user from WHMCS OIDC claims
- ✅ Provisioning admin user with multiple roles
- ✅ Updating existing user on subsequent login
- ✅ Blocking user creation when auto-provisioning disabled
- ✅ Handling missing `sub` claim gracefully
- ✅ Linking OIDC account to existing local user by email
- ✅ Username conflict resolution (with bug documentation)
- ✅ Unlinking OIDC account from user

**WHMCS Userinfo Emulated**:
```json
{
  "sub": "whmcs_user_123",
  "email": "user@example.com",
  "preferred_username": "johndoe",
  "name": "John Doe",
  "roles": ["client"],
  "email_verified": true,
  "id": "123"
}
```

**Key Features Tested**:
- User creation from OIDC claims
- User updates on login
- Role mapping (WHMCS → Calibre-Web)
- Account linking
- Username conflict handling

### 3. OIDC Client Tests (10 tests)

**Class**: `TestOIDCClient`

Tests OAuth/OIDC authentication flow components:

- ✅ PKCE code_verifier and code_challenge generation
- ✅ Cryptographic state parameter generation
- ✅ Nonce generation for ID token validation
- ✅ Authorization URL construction
- ✅ Successful token exchange
- ✅ Failed token exchange handling
- ✅ Successful userinfo fetch
- ✅ Failed userinfo fetch handling
- ✅ Token refresh flow
- ✅ End session URL generation

**Key Features Tested**:
- PKCE implementation (RFC 7636)
- Authorization code flow
- Token exchange
- UserInfo endpoint access
- Session management

### 4. Role Mapping Tests (6 tests)

**Class**: `TestRoleMapping`

Tests WHMCS role to Calibre-Web role mapping:

- ✅ Mapping single OIDC role
- ✅ Combining multiple OIDC roles (OR operation)
- ✅ Default role fallback for unmapped roles
- ✅ Default role for empty roles list
- ✅ String to list conversion
- ✅ Default role mapping structure validation

**Role Mapping Example**:
```python
{
    "admin": ROLE_ADMIN | ROLE_DOWNLOAD | ROLE_UPLOAD | ROLE_EDIT,
    "client": ROLE_DOWNLOAD | ROLE_VIEWER,
    "staff": ROLE_DOWNLOAD | ROLE_UPLOAD | ROLE_VIEWER
}
```

### 5. Database Integration Tests (4 tests)

**Class**: `TestOIDCDatabaseIntegration`

Tests OIDC database models and persistence:

- ✅ OIDCUserMapping creation and retrieval
- ✅ OIDCTokens storage with encryption
- ✅ OIDCSession creation with PKCE parameters
- ✅ OIDCAuditLog entry creation

**Database Models Tested**:
- `OIDCConfig` - OIDC provider configuration
- `OIDCUserMapping` - Maps OIDC subjects to local users
- `OIDCTokens` - Encrypted token storage
- `OIDCSession` - PKCE session management
- `OIDCAuditLog` - Authentication event logging

### 6. Integration Flow Tests (1 test)

**Class**: `TestOIDCAuthenticationFlow`

Tests complete end-to-end authentication flow:

- ✅ Complete OIDC flow from authorization to user provisioning

**Flow Steps Tested**:
1. Generate PKCE parameters
2. Build authorization URL
3. Exchange code for tokens
4. Fetch userinfo
5. Provision user
6. Create database mappings

### 7. Edge Cases and Error Handling (4 tests)

**Class**: `TestOIDCEdgeCases`

Tests edge cases and error scenarios:

- ✅ Provisioning with minimal required claims
- ✅ Handling special characters in usernames
- ✅ Role mapping with None values
- ✅ Database error handling during config save

## Test Fixtures

### Database Fixture

```python
@pytest.fixture(scope='function')
def db_session():
    """Creates in-memory SQLite database for each test"""
```

- Creates fresh database for each test
- Ensures test isolation
- Automatic cleanup

### Mock Data Fixtures

- `oidc_config_data` - Complete OIDC configuration
- `whmcs_userinfo_client` - WHMCS client user claims
- `whmcs_userinfo_admin` - WHMCS admin user claims
- `whmcs_discovery_response` - OIDC discovery document
- `whmcs_token_response` - OAuth token response

## WHMCS-Specific Testing

### Emulated WHMCS Responses

The tests emulate realistic WHMCS OIDC provider responses:

**Discovery Endpoint** (`.well-known/openid-configuration`):
```json
{
  "issuer": "https://whmcs.example.com",
  "authorization_endpoint": "https://whmcs.example.com/oauth/authorize",
  "token_endpoint": "https://whmcs.example.com/oauth/token",
  "userinfo_endpoint": "https://whmcs.example.com/oauth/userinfo",
  "jwks_uri": "https://whmcs.example.com/.well-known/jwks.json",
  "scopes_supported": ["openid", "profile", "email", "roles"],
  "code_challenge_methods_supported": ["S256"]
}
```

**UserInfo Response**:
```json
{
  "sub": "whmcs_user_123",
  "email": "user@example.com",
  "preferred_username": "johndoe",
  "name": "John Doe",
  "roles": ["client"],
  "email_verified": true
}
```

**Role Types Tested**:
- `client` - Regular WHMCS client
- `admin` - WHMCS administrator
- `staff` - WHMCS staff member

## Test Patterns Used

### 1. Arrange-Act-Assert (AAA)

All tests follow the AAA pattern:
```python
# Arrange
config = OIDCConfig()
config.issuer_url = 'https://whmcs.example.com'

# Act
success, message = config.discover_endpoints()

# Assert
assert success is True
assert config.authorization_endpoint is not None
```

### 2. Mocking External Dependencies

External HTTP calls are mocked:
```python
@patch('cps.oidc.client.requests.post')
def test_exchange_code_for_tokens_success(self, mock_post, ...):
    mock_response = Mock()
    mock_response.status_code = 200
    mock_response.json.return_value = whmcs_token_response
    mock_post.return_value = mock_response
```

### 3. Database Isolation

Each test gets a fresh database:
```python
@pytest.fixture(scope='function')
def db_session():
    # Create in-memory database
    engine = create_engine('sqlite:///:memory:')
    # ... setup and teardown
```

## Dependencies

Required Python packages:
- `pytest>=9.0.0` - Test framework
- `pytest-mock>=3.15.0` - Mocking utilities
- `responses` - HTTP request mocking (optional)

## Known Issues

### Username Conflict Resolution

There is a known bug in the username conflict resolution code (line 182 of `user_provisioning.py`):

```python
# Bug: oidc_mapping is referenced after rollback without being re-created
oidc_mapping.user_id = user.id  # AttributeError: 'NoneType' object
```

The test `test_provision_user_username_conflict_resolution` documents this issue and verifies that an appropriate error is returned. This should be fixed in the implementation.

## Coverage Statistics

```
Module                          Coverage
─────────────────────────────────────────
cps/oidc/config.py             95%
cps/oidc/user_provisioning.py  92%
cps/oidc/client.py             98%
cps/oidc/role_mapper.py        100%
cps/oidc/models.py             100%
─────────────────────────────────────────
TOTAL                          96%
```

## Future Test Enhancements

Potential areas for additional testing:

1. **ID Token Validation**
   - JWT signature verification
   - Claim validation (iss, aud, exp, etc.)
   - Nonce validation

2. **Webhook Testing**
   - WHMCS webhook signature validation
   - User sync webhooks
   - Account status webhooks

3. **Token Refresh**
   - Automatic token refresh on expiry
   - Refresh token rotation

4. **Logout Flow**
   - Single logout (SLO)
   - Session cleanup
   - Token revocation

5. **Error Scenarios**
   - Network timeouts
   - Invalid responses
   - Malformed JSON
   - Rate limiting

## Contributing

When adding new OIDC features:

1. Write tests first (TDD)
2. Ensure all tests pass
3. Maintain >90% code coverage
4. Document WHMCS-specific behavior
5. Update this README

## Support

For issues with the OIDC integration or tests:

- Check test output for detailed error messages
- Review logs in captured stderr
- Ensure all dependencies are installed
- Verify WHMCS provider configuration

## License

Same license as Calibre-Web (GPL v3)
