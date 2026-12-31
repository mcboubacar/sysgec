import json
import runpy
from pathlib import Path

from app.security import UNIT_CODE

ROOT = Path(__file__).resolve().parents[2]
REALM = json.loads((ROOT / "infrastructure/keycloak/sysgec-realm.json").read_text())


def test_demo_import_and_existing_realms_use_the_same_admin_only_unit_field():
    [provider] = REALM["components"]["org.keycloak.userprofile.UserProfileProvider"]
    assert provider["providerId"] == "declarative-user-profile"
    [profile] = provider["config"]["kc.user.profile.config"]
    attributes = json.loads(profile)["attributes"]
    [field] = [attr for attr in attributes if attr["name"] == "sysgec_unit_code"]
    setup = runpy.run_path(str(ROOT / "scripts/configure-keycloak-provisioning.py"))
    assert field == setup["UNIT_ATTRIBUTE"]
    assert field["permissions"] == {"view": ["admin"], "edit": ["admin"]}
    assert field["multivalued"] is False
    assert field["validations"]["pattern"]["pattern"] == UNIT_CODE.pattern
    assert {"username", "email", "firstName", "lastName"} <= {a["name"] for a in attributes}

    [frontend] = [c for c in REALM["clients"] if c["clientId"] == "sysgec-frontend"]
    [mapper] = [
        m["config"]
        for m in frontend["protocolMappers"]
        if m["config"].get("claim.name") == field["name"]
    ]
    assert mapper["user.attribute"] == field["name"]
    assert mapper["access.token.claim"] == "true"
    assert mapper["multivalued"] == "false"


def test_demo_account_checker_has_read_only_user_access():
    [api] = [c for c in REALM["clients"] if c["clientId"] == "sysgec-api"]
    assert api["serviceAccountsEnabled"] and not api["publicClient"]
    [service] = [u for u in REALM["users"] if u.get("serviceAccountClientId") == api["clientId"]]
    assert service["enabled"]
    assert service["clientRoles"] == {"realm-management": ["view-users"]}
    assert not service.get("credentials")
    assert not api.get("secret")
