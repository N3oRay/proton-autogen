from collections import defaultdict
from packaging.version import Version
from launchpadlib.launchpad import Launchpad
from functools import wraps
import time
import urllib.request
from datetime import datetime

def measure_execution_time(func):
    @wraps(func)
    def wrapper(*args, **kwargs):
        start_time = time.time()
        result = func(*args, **kwargs)
        end_time = time.time()
        print(f"{func.__name__} exécuté en {end_time - start_time:.4f} secondes")
        return result
    return wrapper

@measure_execution_time
def main():
    MIN_VERSION = Version("2.9.7")

    lp = Launchpad.login_anonymously("ppa-stats", "production")

    ppa = lp.people["n3oray"].getPPAByName(name="proton-autogen")

    versions = defaultdict(int)



    for binary in ppa.getPublishedBinaries():
        version = Version(binary.binary_package_version)

        if version >= MIN_VERSION:
            versions[(binary.binary_package_name, str(version))] += (
                binary.getDownloadCount()
            )

    total = sum(versions.values())

    for (name, version), downloads in versions.items():
        print(f"{name} {version}: {downloads}")

    print(f"\nVersions analysées : {len(versions)}")
    print(f"Téléchargements totaux : {total}")


if __name__ == "__main__":
    main()
