"""Win64 host integration. Both credentials live in this package's private vault."""
import json
import os
from pathlib import Path
import sys

PROFILE_ID = "deepseek-main"
KEY_REF = "env:ONLINECOC_COURSE_DEEPSEEK_KEY"


def bind_source(project_root):
    engineering = Path(project_root).resolve() / "engineering"
    sys.path[:0] = [str(engineering / part) for part in ("ai/src", "backend/src", "data-management")]


def prepare(project_root, data_dir):
    root = Path(project_root).resolve()
    bind_source(root)
    from onlinecoc_ai import trial
    from onlinecoc_ai.contracts import canonical
    from onlinecoc_ai.local_lock import file_lock
    from onlinecoc_ai.profiles import load_profiles, save_profile
    from onlinecoc_ai.vault import Vault

    public = root / "integrations/ai/connection.json"
    settings = json.loads(public.read_bytes())
    os.environ["ONLINECOC_TRIAL_URL"] = settings["directory"].rstrip("/") + "/ai-trial/v1"
    os.environ["ONLINECOC_TRIAL_CA"] = str(public.with_name("trial-ca.pem"))

    os.environ["ONLINECOC_WIN64_PUBLIC_TRIAL"] = "1"
    data = Path(data_dir).resolve()
    data.mkdir(parents=True, exist_ok=True)
    config = data / "ai-providers.json"
    with file_lock(data / "preset-init"):
        if not config.exists():
            owner = json.loads((root / "engineering/ai/examples/ai-providers.json").read_bytes())["profiles"][0]
            owner.update(profileId=PROFILE_ID, credentialRef=KEY_REF, enabled=True, model="deepseek-flash",
                         adapter="deepseek-chat", baseUrl="https://api.deepseek.com", allowPrivateEndpoint=False)
            tmp = config.with_suffix(".new")
            tmp.write_bytes(canonical({"schemaVersion": 1, "profiles": [owner, trial.profile()]}))
            os.replace(tmp, config)
        elif trial.ID not in load_profiles(config):
            save_profile(trial.profile(), config, expected_revision=0)
    class PackageVault(Vault):
        public_trial = True

        def get(self, reference):
            if reference == trial.REFERENCE:
                return "onlinecoc-public-win64-preview"
            return super().get(reference)

    return config, PackageVault(data / "private/credentials.json")


def credential_loader(vault):
    from onlinecoc_ai import trial
    from onlinecoc_ai.errors import require

    def load(profile):
        if profile["profileId"] == trial.ID:
            reference, adapter = trial.REFERENCE, "compatible-chat"
            url = os.environ["ONLINECOC_TRIAL_URL"]
        else:
            require(profile["profileId"] == PROFILE_ID, "COURSE_PRESET_CHANGED")
            reference, adapter, url = KEY_REF, "deepseek-chat", "https://api.deepseek.com"
        require(profile["credentialRef"] == reference and profile["adapter"] == adapter
                and profile["baseUrl"] == url and profile["model"] == "deepseek-flash"
                and not profile["allowPrivateEndpoint"], "COURSE_PRESET_CHANGED")
        value = vault.get(reference)
        require(bool(value), "CREDENTIAL_MISSING")
        return value
    return load


def provider_factory(vault):
    from onlinecoc_ai.providers import create_provider
    def factory(profile, **options):
        options["credential_loader"] = credential_loader(vault)
        return create_provider(profile, **options)
    return factory


def bind_backend_vault(vault):
    from onlinecoc_ai.providers.compatible import CompatibleProvider
    CompatibleProvider.__init__.__kwdefaults__["credential_loader"] = credential_loader(vault)
