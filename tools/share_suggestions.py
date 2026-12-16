"""Make shareable copies of the suggested-update files for GitHub and the online app.

    python -m tools.share_suggestions

Reads data/suggestions/ (not in git: the files hold Outlook and SharePoint links) and writes copies without those links
to data/suggestions_shared/ (in git). Run it before `git add .` whenever the online copy should show the latest
suggestions. Reviewing (Accept, Reject, Put all) still happens on this computer; decisions are in data/sff.db.
"""
from sff import config as C, suggestions as SG


def main():
    out = SG.share()
    print(f"Wrote {len(out)} shareable file(s) to {C.SUGGESTIONS_SHARED_DIR}:")
    for f in out:
        print("  " + f.name)


if __name__ == "__main__":
    main()
