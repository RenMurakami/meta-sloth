"""What is used when a setting is not in the environment."""

KAS_CONFIG = "meta-sloth/kas/sloth-orin-nano.yml:meta-sloth/kas/machine-nvme.yml"
MACHINE = "sloth-orin-nano-nvme"
BUILD_DIR = "build-sloth"
KEYS = "sloth-authorized_keys"
PWHASH = "sloth-root-password.hash"
SIGN_KEY = "sloth-swupdate.key"
SIGN_PUBKEY = "sloth-swupdate.pub"
DOCKER_IMAGE = "yocto-jetson:wrynose"

# CI clones the layers itself, so nothing comes from the workspace of the user.
CI_KAS_CONFIG = "meta-sloth/kas/sloth-orin-nano-fetch.yml:meta-sloth/kas/machine-nvme.yml"
