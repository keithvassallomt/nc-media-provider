#!/usr/bin/env python3
"""The version and changelog steps of a release, for `just release` and the Release workflow.

Usage:
  tools/release.py version          print the current versionName
  tools/release.py bump VERSION     check CHANGELOG.md has changes for VERSION, date its section, set the version,
                                    and write the stores' "what's new" for the new versionCode
  tools/release.py notes VERSION    print VERSION's changelog section, the GitHub release notes
  tools/release.py store-notes      check the stores' "what's new" for the current versionCode, and print its path

VERSION is MAJOR.MINOR.PATCH. bump takes the changes from VERSION's own section if there is one, otherwise it turns
[Unreleased] into VERSION's section. The "what's new" is fastlane/metadata/android/en-US/changelogs/<versionCode>.txt,
which F-Droid shows and the Release workflow sends to Google Play as the release notes. bump makes it from the
section's changes, or keeps the file if one is already there, written by hand. Either way it must fit the stores'
limit of 500 characters. bump changes files only when every check passes, and never touches git.
"""
import datetime
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CHANGELOG = ROOT / "CHANGELOG.md"
GRADLE = ROOT / "app" / "build.gradle.kts"
STORE_NOTES = ROOT / "fastlane" / "metadata" / "android" / "en-US" / "changelogs"
# Google Play's limit for release notes, and F-Droid's for "what's new".
STORE_NOTES_LIMIT = 500
REPO_URL = "https://github.com/keithvassallomt/nc-media-provider"
CATEGORIES = ("Added", "Changed", "Deprecated", "Removed", "Fixed", "Security")

SEMVER = re.compile(r"(0|[1-9]\d*)\.(0|[1-9]\d*)\.(0|[1-9]\d*)")
HEADING = re.compile(r"## \[([^\]]+)\](?: - (\d{4}-\d{2}-\d{2}))?\s*")
LINK = re.compile(r"\[[^\]]+\]: \S+\s*")
INLINE_LINK = re.compile(r"\[([^\]]+)\]\([^)]*\)")
ITEM = re.compile(r"\s*[-*] \S")
VERSION_CODE = re.compile(r"^(\s*versionCode = )(\d+)$", re.M)
VERSION_NAME = re.compile(r'^(\s*versionName = ")([^"]+)(")$', re.M)


class ReleaseError(Exception):
    pass


class Section:
    def __init__(self, name, date, lines):
        self.name, self.date, self.lines = name, date, lines

    def items(self):
        return [line for line in self.lines if ITEM.match(line)]


def semver(text):
    m = SEMVER.fullmatch(text)
    if not m:
        raise ReleaseError(f"{text!r} isn't a version: use MAJOR.MINOR.PATCH, such as 1.5.0.")
    return tuple(int(part) for part in m.groups())


def parse_changelog():
    """Split CHANGELOG.md into the text before the first section and the sections. The link references are dropped:
    write_changelog makes them again from the headings."""
    lines = CHANGELOG.read_text(encoding="utf-8").splitlines()
    end = len(lines)
    while end and (not lines[end - 1].strip() or LINK.fullmatch(lines[end - 1])):
        end -= 1
    starts = [i for i in range(end) if lines[i].startswith("## ")]
    sections = []
    for n, start in enumerate(starts):
        m = HEADING.fullmatch(lines[start])
        if not m:
            raise ReleaseError(f"CHANGELOG.md line {start + 1} should be '## [VERSION] - YYYY-MM-DD': {lines[start]}")
        stop = starts[n + 1] if n + 1 < len(starts) else end
        sections.append(Section(m.group(1), m.group(2), lines[start + 1:stop]))
    return lines[:starts[0] if starts else end], sections


def write_changelog(preamble, sections):
    out = list(preamble)
    for s in sections:
        out.append(f"## [{s.name}]" + (f" - {s.date}" if s.date else ""))
        out += s.lines
    while out and not out[-1].strip():
        out.pop()
    released = [s.name for s in sections if s.name != "Unreleased"]
    links = []
    if any(s.name == "Unreleased" for s in sections):
        target = f"compare/v{released[0]}...HEAD" if released else "commits/main"
        links.append(f"[unreleased]: {REPO_URL}/{target}")
    for n, name in enumerate(released):
        target = f"compare/v{released[n + 1]}...v{name}" if n + 1 < len(released) else f"releases/tag/v{name}"
        links.append(f"[{name}]: {REPO_URL}/{target}")
    CHANGELOG.write_text("\n".join(out + [""] + links) + "\n", encoding="utf-8")


def check_categories(section):
    for line in section.lines:
        if line.startswith("### ") and line[4:].strip() not in CATEGORIES:
            raise ReleaseError(f"CHANGELOG.md [{section.name}] has '{line.strip()}': "
                               f"use one of {', '.join(CATEGORIES)}.")


def store_text(section):
    """The section's changes as the stores' "what's new": one bullet each, without the headings or Markdown."""
    bullets = []
    for line in section.lines:
        if ITEM.match(line):
            bullets.append(line.strip()[2:].strip())
        elif line.strip() and not line.startswith("#") and bullets:
            bullets[-1] += " " + line.strip()  # a change wrapped onto the next line
    text = "\n".join(f"• {b}" for b in bullets) + "\n"
    return INLINE_LINK.sub(r"\1", text).replace("**", "").replace("`", "")


def check_store_text(path, text):
    name = path.relative_to(ROOT)
    if not text.strip():
        raise ReleaseError(f"{name} is empty.")
    if len(text) > STORE_NOTES_LIMIT:
        raise ReleaseError(f"{name} is {len(text)} characters, over the stores' limit of {STORE_NOTES_LIMIT}: "
                           "shorten it.")


def read_gradle():
    text = GRADLE.read_text(encoding="utf-8")
    codes, names = VERSION_CODE.findall(text), VERSION_NAME.findall(text)
    if len(codes) != 1 or len(names) != 1:
        raise ReleaseError(f"Expected one versionCode and one versionName in {GRADLE.relative_to(ROOT)}.")
    return text, int(codes[0][1]), names[0][1]


def bump(version):
    new = semver(version)
    text, code, current = read_gradle()
    if new < semver(current):
        raise ReleaseError(f"{version} is older than the current version, {current}.")

    preamble, sections = parse_changelog()
    unreleased = next((s for s in sections if s.name == "Unreleased"), None)
    section = next((s for s in sections if s.name == version), None)
    for s in sections:
        if s is not section and s.name != "Unreleased" and semver(s.name) >= new:
            raise ReleaseError(f"CHANGELOG.md already has {s.name}, which isn't older than {version}.")
    if section:
        if unreleased and unreleased.items():
            raise ReleaseError(f"CHANGELOG.md lists changes under both [Unreleased] and [{version}]: "
                               f"move them into [{version}].")
    elif unreleased and unreleased.items():
        section = Section(version, None, unreleased.lines)
        unreleased.lines = [""]
        sections.insert(sections.index(unreleased) + 1, section)
    if not section or not section.items():
        raise ReleaseError(f"CHANGELOG.md has no changes for {version}: list them under ## [Unreleased].")
    check_categories(section)

    new_code = code + 1 if new > semver(current) else code
    notes_path = STORE_NOTES / f"{new_code}.txt"
    if notes_path.exists():
        notes_text, notes_made = notes_path.read_text(encoding="utf-8"), False
        check_store_text(notes_path, notes_text)
    else:
        notes_text, notes_made = store_text(section), True
        if len(notes_text) > STORE_NOTES_LIMIT:
            raise ReleaseError(f"The stores' \"what's new\" made from [{version}] is {len(notes_text)} characters, "
                               f"over their limit of {STORE_NOTES_LIMIT}: write a shorter one in "
                               f"{notes_path.relative_to(ROOT)}, then release again.")

    section.date = datetime.date.today().isoformat()
    write_changelog(preamble, sections)
    count = len(section.items())
    print(f"CHANGELOG.md: [{version}] - {section.date}, {count} change{'' if count == 1 else 's'}")
    if new > semver(current):
        text = VERSION_CODE.sub(lambda m: f"{m.group(1)}{code + 1}", text)
        text = VERSION_NAME.sub(lambda m: f"{m.group(1)}{version}{m.group(3)}", text)
        GRADLE.write_text(text, encoding="utf-8")
        print(f"{GRADLE.relative_to(ROOT)}: versionName {current} to {version}, versionCode {code} to {code + 1}")
    else:
        print(f"{GRADLE.relative_to(ROOT)}: already {version} (versionCode {code})")
    if notes_made:
        notes_path.write_text(notes_text, encoding="utf-8")
        print(f"{notes_path.relative_to(ROOT)}: made from [{version}], {len(notes_text)} characters")
    else:
        print(f"{notes_path.relative_to(ROOT)}: kept as written, {len(notes_text)} characters")


def store_notes():
    code = read_gradle()[1]
    path = STORE_NOTES / f"{code}.txt"
    if not path.exists():
        raise ReleaseError(f"{path.relative_to(ROOT)} is missing: it's the stores' \"what's new\" for versionCode "
                           f"{code}, and `just release` writes it.")
    check_store_text(path, path.read_text(encoding="utf-8"))
    print(path.relative_to(ROOT))


def notes(version):
    semver(version)
    section = next((s for s in parse_changelog()[1] if s.name == version), None)
    if not section or not section.items():
        raise ReleaseError(f"CHANGELOG.md has no changes for {version}.")
    lines = list(section.lines)
    while lines and not lines[0].strip():
        lines.pop(0)
    while lines and not lines[-1].strip():
        lines.pop()
    print("\n".join(lines))


def main(args):
    if args == ["version"]:
        print(read_gradle()[2])
    elif len(args) == 2 and args[0] == "bump":
        bump(args[1])
    elif len(args) == 2 and args[0] == "notes":
        notes(args[1])
    elif args == ["store-notes"]:
        store_notes()
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    try:
        main(sys.argv[1:])
    except ReleaseError as e:
        sys.exit(f"error: {e}")
