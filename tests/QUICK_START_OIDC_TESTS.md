# Quick Start: OIDC Tests

## Run All Tests

```bash
cd /usr/src/calibre-web
pytest tests/test_oidc.py -v
```

## Expected Output

```
============================== 44 passed in 1.17s ===============================
```

## Run Specific Test Categories

### Configuration Tests Only
```bash
pytest tests/test_oidc.py::TestOIDCConfig -v
```

### User Provisioning Tests Only
```bash
pytest tests/test_oidc.py::TestUserProvisioning -v
```

### OIDC Client Tests Only
```bash
pytest tests/test_oidc.py::TestOIDCClient -v
```

### Role Mapping Tests Only
```bash
pytest tests/test_oidc.py::TestRoleMapping -v
```

### Database Integration Tests Only
```bash
pytest tests/test_oidc.py::TestOIDCDatabaseIntegration -v
```

## Run Single Test

```bash
pytest tests/test_oidc.py::TestOIDCConfig::test_discover_endpoints_success -v
```

## Useful Options

### Show detailed output
```bash
pytest tests/test_oidc.py -vv
```

### Show print statements
```bash
pytest tests/test_oidc.py -v -s
```

### Stop on first failure
```bash
pytest tests/test_oidc.py -v -x
```

### Run last failed tests only
```bash
pytest tests/test_oidc.py -v --lf
```

### Show test durations
```bash
pytest tests/test_oidc.py -v --durations=10
```

## Test Categories Breakdown

| Category | Tests | What It Tests |
|----------|-------|---------------|
| **Configuration** | 11 | Encryption, discovery, validation |
| **User Provisioning** | 8 | User creation, updates, linking |
| **OIDC Client** | 10 | OAuth flows, PKCE, tokens |
| **Role Mapping** | 6 | WHMCS → Calibre role mapping |
| **Database** | 4 | Model persistence |
| **Integration** | 1 | End-to-end flow |
| **Edge Cases** | 4 | Error handling |

## What's Tested

✅ **Security**
- Fernet encryption for secrets
- PKCE code challenge (S256)
- State/nonce validation
- HTTPS enforcement

✅ **User Management**
- Auto-provision from OIDC
- Update on login
- Link existing accounts
- Role mapping

✅ **OAuth/OIDC Flow**
- Authorization URL generation
- Token exchange
- UserInfo fetch
- Token refresh
- Logout

✅ **Database**
- Config storage
- User mappings
- Token encryption
- Session tracking
- Audit logging

## Troubleshooting

### Missing pytest

```bash
pip install pytest pytest-mock --break-system-packages
```

### Import errors

```bash
# Make sure you're in the calibre-web directory
cd /usr/src/calibre-web
export PYTHONPATH=/usr/src/calibre-web:$PYTHONPATH
```

### Database errors

Tests use in-memory SQLite. If you see database errors, ensure:
- SQLAlchemy is installed
- No other tests are interfering (tests are isolated)

## Files

- **Test Suite**: `/usr/src/calibre-web/tests/test_oidc.py`
- **Documentation**: `/usr/src/calibre-web/tests/README_OIDC_TESTS.md`
- **Summary**: `/usr/src/calibre-web/tests/OIDC_TEST_SUMMARY.md`

## Quick Test Examples

### Test WHMCS User Provisioning
```bash
pytest tests/test_oidc.py::TestUserProvisioning::test_provision_new_user_from_oidc -v
```

### Test PKCE Generation
```bash
pytest tests/test_oidc.py::TestOIDCClient::test_generate_pkce_pair -v
```

### Test Complete Auth Flow
```bash
pytest tests/test_oidc.py::TestOIDCAuthenticationFlow::test_complete_authentication_flow -v
```

## Success Criteria

All tests passing = OIDC integration is working correctly!

```
============================== 44 passed in 1.17s ===============================
```
