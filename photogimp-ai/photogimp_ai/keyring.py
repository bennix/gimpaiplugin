import subprocess

KEYCHAIN_SERVICE = "PhotoGIMP AI ZenMux"
KEYCHAIN_ACCOUNT = "zenmux-api-key"


class KeychainError(RuntimeError):
    pass


def _failure_message(result, fallback, secret=None):
    message = (result.stderr or result.stdout or fallback).strip()
    if secret:
        message = message.replace(secret, "[redacted]")
    return message


class MacOSKeychain:
    def __init__(self, runner=None):
        self._runner = runner or subprocess.run

    def save(self, api_key):
        args = [
            "security",
            "add-generic-password",
            "-U",
            "-s",
            KEYCHAIN_SERVICE,
            "-a",
            KEYCHAIN_ACCOUNT,
            "-w",
            api_key,
        ]
        result = self._runner(args, capture_output=True, text=True)
        if result.returncode != 0:
            message = _failure_message(result, "Keychain save failed", secret=api_key)
            raise KeychainError(message)

    def read(self):
        args = [
            "security",
            "find-generic-password",
            "-s",
            KEYCHAIN_SERVICE,
            "-a",
            KEYCHAIN_ACCOUNT,
            "-w",
        ]
        result = self._runner(args, capture_output=True, text=True)
        if result.returncode != 0:
            return None
        return result.stdout.strip() or None

    def clear(self):
        args = [
            "security",
            "delete-generic-password",
            "-s",
            KEYCHAIN_SERVICE,
            "-a",
            KEYCHAIN_ACCOUNT,
        ]
        result = self._runner(args, capture_output=True, text=True)
        if result.returncode not in (0, 44):
            message = _failure_message(result, "Keychain clear failed")
            raise KeychainError(message)
