import hashlib
import html
import json
import os
import posixpath
import re
import zipfile

SITE_URL = "https://prompts.sidc.ai"
REPO_URL = "https://github.com/siddharthachaturvedi/prompts"
SKILLS_DIR = "skills"

# ── Prompts: eight workstreams, each shown on the page as a verb (a "move"). ──
# Every prompt sits in exactly one. check_mece() enforces it.
CATEGORY_ORDER = [
    "Prompting & Thinking Systems",
    "Customer Discovery & Segmentation",
    "Market & Competitive Intelligence",
    "Product Planning & Experimentation",
    "Positioning, Pricing & GTM",
    "Finance & Fundraising",
    "Org Design & Change",
    "Decision Quality & Executive Synthesis",
]

MOVES = {
    "Prompting & Thinking Systems": ("Think", "Sharpen the question before you answer it"),
    "Customer Discovery & Segmentation": ("Discover", "Find the customer and the problem"),
    "Market & Competitive Intelligence": ("Size up", "Read the market and the competition"),
    "Product Planning & Experimentation": ("Build", "Decide what to make, then test it"),
    "Positioning, Pricing & GTM": ("Sell", "Position it, price it, take it to market"),
    "Finance & Fundraising": ("Fund", "Make the numbers and the raise work"),
    "Org Design & Change": ("Run", "Lead the team and the change"),
    "Decision Quality & Executive Synthesis": ("Decide", "Stress test the call, then make it"),
}

# ── Skills: four groups. Every skill sits in exactly one and answers one question. ──
# The first group holds the megaskill, which runs the skills of the other three in one pass.
# This is site metadata, kept here so each SKILL.md keeps only the standard frontmatter.
# check_skills() stops the build if a skill folder is missing from this table, or the
# table names a skill that has no folder.
SKILL_GROUPS = [
    ("All in one", "Run every skill below in one pass"),
    ("Coordinate", "Give every agent the context, and move work between them"),
    ("Verify", "Test instructions and claims before anyone relies on them"),
    ("Refine", "Make the writing plain and the collection lean"),
]

SKILL_INDEX = {
    "megaskill": ("All in one", 1, "How do I get my whole agent system working in one pass?"),
    "full-context-backbone": ("Coordinate", 1, "What does every agent need to know before it starts?"),
    "handoff": ("Coordinate", 2, "What has to travel with work when it changes hands?"),
    "fresh-agent-test": ("Verify", 1, "Does this instruction work for someone who was not there?"),
    "claims-audit": ("Verify", 2, "Is what we say about ourselves true?"),
    "plainspoken": ("Refine", 1, "Is what we write clear?"),
    "grooming": ("Refine", 2, "Is what we keep still worth keeping?"),
}

# Skills that were folded into another one: old name, the skill that holds it now, and the
# file its text lives in. Old links land on that skill, and an old raw link on that file.
SKILL_FOLDS = {
    "backbone-claude-code": ("full-context-backbone", "references/claude-code.md"),
    "backbone-codex": ("full-context-backbone", "references/codex.md"),
    "backbone-vibe": ("full-context-backbone", "references/vibe.md"),
    "grooming-engine": ("grooming", "SKILL.md"),
    "confluence-distill-archive": ("grooming", "references/confluence.md"),
    "prompt-library-grooming": ("grooming", "references/prompt-library.md"),
}
SKILL_ALIASES = {old: slug for old, (slug, _) in SKILL_FOLDS.items()}

TEXT_FILES = (".md", ".yaml", ".yml", ".txt", ".json")

ACRONYMS = {
    "ab": "A/B",
    "crit": "CRIT",
    "gtm": "GTM",
    "jtbd": "JTBD",
    "mvp": "MVP",
    "prd": "PRD",
    "swot": "SWOT",
    "tam": "TAM",
}

SMALL_WORDS = {"a", "an", "and", "for", "in", "of", "on", "or", "the", "to"}

PHRASE_FIXES = (
    ("Meta Prompt to Auto Prompt", "Meta Prompt to Auto-Prompt"),
    ("Lean MVP Customer Validation", "Lean MVP and Customer Validation"),
    ("Motivation Job Redesign", "Motivation and Job Redesign"),
    ("Strategic Pre Mortem", "Strategic Pre-Mortem"),
    ("Project Pre Mortem", "Project Pre-Mortem"),
    ("Multi Framework", "Multi-Framework"),
    ("Context Aware", "Context-Aware"),
    ("Go to Market", "Go-To-Market"),
    ("Market Sizing TAM Analysis", "Market Sizing & TAM Analysis"),
    ("Customer Persona Segmentation", "Customer Persona & Segmentation"),
    ("SWOT Five Forces", "SWOT + Five Forces"),
    ("Financial Modeling Unit Economics", "Financial Modeling & Unit Economics"),
    ("Risk Assessment Scenario Planning", "Risk Assessment & Scenario Planning"),
    ("Market Entry Expansion Strategy", "Market Entry & Expansion Strategy"),
)


def format_slug_title(slug):
    """Convert a filename slug into a display title without damaging acronyms."""
    words = []
    for i, token in enumerate(re.split(r"[_-]+", slug)):
        lower = token.lower()
        if lower in ACRONYMS:
            words.append(ACRONYMS[lower])
        elif lower in SMALL_WORDS and i != 0:
            words.append(lower)
        else:
            words.append(lower.capitalize())

    title = " ".join(words)
    for old, new in PHRASE_FIXES:
        title = title.replace(old, new)
    return title


def create_title(filename):
    """Convert filename like '00_meta_prompt.md' into '00 - Meta Prompt'."""
    name, _ = os.path.splitext(filename)
    match = re.match(r'^(\d+)[_-](.*)', name)
    if match:
        return f"{match.group(1)} - {format_slug_title(match.group(2))}"
    return format_slug_title(name)



def first_sentence(text):
    """The opening sentence of a skill description: what it does, without the trigger phrases."""
    first = re.match(r"^.*?[.!?](?=\s|$)", text)
    return first.group(0) if first else text



def install_line():
    """The one sentence a visitor gives their own agent. It points at the install guide below."""
    return (f"Read {SITE_URL}/{SKILLS_DIR}/install.md and follow it: install every skill it lists on my system, "
            "then ask me questions to adapt them to my tools and my work.")


def word_count(text):
    return len(text.split())


def parse_frontmatter(source):
    """Split '---' frontmatter from the body. Values may be quoted. Returns (fields, body)."""
    if not source.startswith("---"):
        return {}, source.strip()
    parts = source.split("---", 2)
    if len(parts) < 3:
        return {}, source.strip()
    fields = {}
    for line in parts[1].strip().splitlines():
        key, sep, val = line.partition(":")
        if sep:
            val = val.strip()
            if len(val) >= 2 and val[0] == val[-1] and val[0] in "\"'":
                val = val[1:-1]
            fields[key.strip().lower()] = val
    return fields, parts[2].strip()


def local_links(markdown):
    """Relative link targets in a Markdown text: the files a skill points its reader at."""
    targets = re.findall(r"\]\(([^)\s]+)\)", markdown)
    return [t.split("#")[0] for t in targets if not re.match(r"^(https?:|mailto:|#)", t) and t.split("#")[0]]


# ═══════════════════════════ Skills ═══════════════════════════

# The megaskill runs every other skill in one pass. It carries a copy of each in
# skills/megaskill/parts/<name>/, so it is complete on its own and never falls behind.
MEGASKILL = "megaskill"
MEGASKILL_PARTS = ["full-context-backbone", "handoff", "fresh-agent-test", "claims-audit", "plainspoken", "grooming"]

# A part's reference files point their reader at "this skill's `SKILL.md`". Inside the
# megaskill that file is saved as README.md, so the copy has to say so.
OWN_SKILL_FILE = "this skill's `SKILL.md`"


def part_copy(rel, data):
    """The bytes a part's file is saved with inside the megaskill: SKILL.md is renamed
    README.md, so pointers to it, in prose or as a relative link, are renamed too."""
    if not rel.endswith(TEXT_FILES):
        return data
    text = data.decode("utf-8").replace(OWN_SKILL_FILE, "this skill's `README.md`")
    text = re.sub(r"\]\(((?:\.\./)*)SKILL\.md(#[^)\s]*)?\)",
                  lambda m: f"]({m.group(1)}README.md{m.group(2) or ''})", text)
    return text.encode("utf-8")


def sync_megaskill(base_dir):
    """Copy the latest of each part into skills/megaskill/parts/. Each SKILL.md is saved as
    README.md, so no agent loads a copy as a second skill, and pointers to it are renamed to
    match. Files that no part has any more are reported, never deleted."""
    parts_dir = os.path.join(base_dir, SKILLS_DIR, MEGASKILL, "parts")
    wanted = {}
    for name in MEGASKILL_PARTS:
        source = os.path.join(base_dir, SKILLS_DIR, name)
        assert os.path.isfile(os.path.join(source, "SKILL.md")), f"megaskill part {name} has no SKILL.md"
        for root, _, names in os.walk(source):
            for filename in names:
                if filename.startswith("."):
                    continue
                rel = os.path.relpath(os.path.join(root, filename), source).replace(os.sep, "/")
                with open(os.path.join(root, filename), "rb") as f:
                    wanted[f"{name}/{'README.md' if rel == 'SKILL.md' else rel}"] = part_copy(rel, f.read())
    present = set()
    for root, _, names in os.walk(parts_dir):
        for filename in names:
            if not filename.startswith("."):
                present.add(os.path.relpath(os.path.join(root, filename), parts_dir).replace(os.sep, "/"))
    extra = sorted(present - set(wanted))
    if extra:
        raise SystemExit("skills/megaskill/parts/ holds files no skill has any more. Move them out, then build again:\n  "
                         + "\n  ".join(extra))
    changed = 0
    for rel, data in sorted(wanted.items()):
        path = os.path.join(parts_dir, rel)
        if os.path.isfile(path):
            with open(path, "rb") as f:
                if f.read() == data:
                    continue
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "wb") as f:
            f.write(data)
        changed += 1
    stale = [rel for rel, data in wanted.items() if rel.endswith(TEXT_FILES)
             and (OWN_SKILL_FILE.encode() in data or re.search(rb"\]\((?:\.\./)*SKILL\.md[#)]", data))]
    assert not stale, f"megaskill parts still point at SKILL.md: {stale}"
    print(f"Synced megaskill parts ({len(wanted)} files, {changed} updated)")


def load_skills(base_dir):
    """Read every skills/<name>/ folder into a site record: SKILL.md plus every file beside it."""
    skills = []
    skills_dir = os.path.join(base_dir, SKILLS_DIR)
    group_rank = {name: i for i, (name, _) in enumerate(SKILL_GROUPS)}

    for slug in sorted(os.listdir(skills_dir)):
        if slug in SKILL_FOLDS:
            continue  # an old address kept working by write_legacy_skills, not a skill of its own
        skill_dir = os.path.join(skills_dir, slug)
        filepath = os.path.join(skill_dir, "SKILL.md")
        if not os.path.isfile(filepath):
            continue
        with open(filepath, 'r', encoding='utf-8') as f:
            source = f.read()
        fields, body = parse_frontmatter(source)

        heading = re.search(r'^#\s+(.+)$', body, re.MULTILINE)
        title = heading.group(1).strip() if heading else format_slug_title(slug)

        # Every other file in the folder is part of the skill. The page shows them, the zip carries them.
        files = []
        for root, _, names in os.walk(skill_dir):
            for name in names:
                if name.startswith("."):
                    continue
                path = os.path.relpath(os.path.join(root, name), skill_dir).replace(os.sep, "/")
                if path == "SKILL.md":
                    continue
                record = {"path": path, "content": ""}
                if name.endswith(TEXT_FILES):
                    with open(os.path.join(root, name), 'r', encoding='utf-8') as f:
                        record["content"] = f.read()
                files.append(record)
        files.sort(key=lambda r: r["path"])

        group, step, question = SKILL_INDEX.get(slug, ("", 0, ""))
        words = word_count(body) + sum(word_count(r["content"]) for r in files if r["path"].endswith(".md"))
        skills.append({
            "filename": f"skill-{slug}.md",
            "type": "skill",
            "slug": slug,
            "name": fields.get("name", ""),
            "title": title,
            "category": group,
            "categoryRank": group_rank.get(group, len(SKILL_GROUPS)),
            "step": step,
            "question": question,
            "level": "",
            "mode": "",
            "link": f"{REPO_URL}/tree/main/{SKILLS_DIR}/{slug}",
            "zip": f"{SKILLS_DIR}/{slug}.zip",
            "tags": [],
            "words": words,
            "description": fields.get("description", ""),
            "files": files,
            "content": body,
            "source": source,
        })

    return sorted(skills, key=lambda s: (s["categoryRank"], s["step"], s["slug"]))


def check_skills(base_dir, skills):
    """Stop the build if a skill is incomplete, or the skills stop being MECE.

    Complete: valid frontmatter whose name matches the folder, a one-line description
    that stays valid YAML, a title, and every local file a skill links to is present.
    MECE: every skill sits in one known group and answers one question no other skill
    answers. Steps order the skills inside a group, 1..n with no repeats.
    """
    problems = []
    slugs = {s["slug"] for s in skills}
    for slug in sorted(set(SKILL_INDEX) - slugs):
        problems.append(f"{slug}: listed in SKILL_INDEX but has no skills/{slug}/SKILL.md")
    for slug in sorted(set(SKILL_ALIASES) & slugs):
        problems.append(f"{slug}: is a folder and also an alias of {SKILL_ALIASES[slug]}")
    for old, (slug, path) in SKILL_FOLDS.items():
        if not os.path.isfile(os.path.join(base_dir, SKILLS_DIR, slug, path)):
            problems.append(f"{old}: folded into {slug}/{path}, which does not exist")
    questions = {}
    steps = {}
    for s in skills:
        slug = s["slug"]
        if slug not in SKILL_INDEX:
            problems.append(f"{slug}: not in SKILL_INDEX, so it has no group")
            continue
        if s["name"] != slug:
            problems.append(f"{slug}: frontmatter name is '{s['name']}', expected '{slug}'")
        description = s["description"]
        if not description:
            problems.append(f"{slug}: no description")
        elif ": " in description and not re.search(r'^description:\s*["\']', s["source"], re.MULTILINE):
            problems.append(f"{slug}: description holds ': ' unquoted, which breaks YAML")
        if not re.search(r'^#\s+\S', s["source"], re.MULTILINE):
            problems.append(f"{slug}: no '# Title' heading")
        skill_dir = os.path.join(base_dir, SKILLS_DIR, slug)
        # Check the files as they are on disk: the page copy has its links pointed at the site root.
        for name in ["SKILL.md"] + [r["path"] for r in s["files"] if r["path"].endswith(TEXT_FILES)]:
            with open(os.path.join(skill_dir, name), 'r', encoding='utf-8') as f:
                text = f.read()
            here = os.path.dirname(os.path.join(skill_dir, name))
            for target in local_links(text):
                resolved = os.path.normpath(os.path.join(here, target))
                if not resolved.startswith(skill_dir + os.sep) or not os.path.isfile(resolved):
                    problems.append(f"{slug}/{name}: links to {target}, which is not a file in the skill")
        q = s["question"].lower()
        if q in questions:
            problems.append(f"{slug}: same question as {questions[q]}")
        questions[q] = slug
        steps.setdefault(s["category"], []).append(s["step"])
    for group, _ in SKILL_GROUPS:
        found = sorted(steps.get(group, []))
        if not found:
            problems.append(f"{group}: no skills")
        elif found != list(range(1, len(found) + 1)):
            problems.append(f"{group}: steps are {found}, expected 1 to {len(found)} with no repeats")
    if problems:
        raise SystemExit("Skill check failed:\n  " + "\n  ".join(problems))


def write_skill_zips(base_dir, skills):
    """Write skills/<name>.zip for each skill: its whole folder, ready to unzip into a skills directory.

    Entries are sorted and dated 1980-01-01, so a zip only changes when a file in it does.
    """
    for s in skills:
        skill_dir = os.path.join(base_dir, SKILLS_DIR, s["slug"])
        paths = ["SKILL.md"] + [r["path"] for r in s["files"]]
        output_path = os.path.join(base_dir, s["zip"])
        tmp_path = output_path + ".tmp"
        with zipfile.ZipFile(tmp_path, "w", zipfile.ZIP_DEFLATED) as archive:
            for path in sorted(paths):
                info = zipfile.ZipInfo(f"{s['slug']}/{path}", date_time=(1980, 1, 1, 0, 0, 0))
                info.external_attr = 0o644 << 16
                info.compress_type = zipfile.ZIP_DEFLATED
                with open(os.path.join(skill_dir, path), "rb") as f:
                    archive.writestr(info, f.read())
        with open(tmp_path, "rb") as f:
            new = f.read()
        old = open(output_path, "rb").read() if os.path.exists(output_path) else None
        if new != old:
            os.replace(tmp_path, output_path)
        else:
            os.remove(tmp_path)
    print(f"Wrote {len(skills)} skill zips")


def write_install_guide(base_dir, skills):
    """Write skills/install.md, the page an agent reads to install every skill.

    The prose lives in skills/install.template.md. The table is generated here, so the
    guide can never list a skill, or a supporting file, that is not on the site.
    """
    with open(os.path.join(base_dir, SKILLS_DIR, "install.template.md"), 'r', encoding='utf-8') as f:
        guide = f.read()
    rows = ["| Skill | What it does | File | Supporting files |", "|---|---|---|---|"]
    for s in skills:
        base = f"{SITE_URL}/{SKILLS_DIR}/{s['slug']}"
        extras = "<br>".join(f"{base}/{r['path']}" for r in s["files"]) or "-"
        rows.append(f"| `{s['slug']}` | {first_sentence(s['description'])} | {base}/SKILL.md | {extras} |")
    folds = ["| Old folder | Now inside |", "|---|---|"]
    for old, (slug, path) in SKILL_FOLDS.items():
        folds.append(f"| `{old}` | `{slug}/{path}` |")
    guide = (guide.replace("{{ SKILL_TABLE }}", "\n".join(rows))
                  .replace("{{ OLD_SKILLS }}", "\n".join(folds))
                  .replace("{{ SKILLS_URL }}", f"{SITE_URL}/{SKILLS_DIR}/")
                  .replace("{{ SITE_URL }}", SITE_URL))
    assert "{{" not in guide, "unfilled placeholder in the install guide"
    with open(os.path.join(base_dir, SKILLS_DIR, "install.md"), 'w', encoding='utf-8') as f:
        f.write(guide)
    print("Wrote skills/install.md")


def write_skills_forward(base_dir, links):
    """skills/index.html used to be its own page. It now forwards an old link to the skill's
    page (an old skill name to the file that holds its text now), and anything else to the
    Skills section."""
    skill_links = {k: v for k, v in links.items() if k.startswith("skill-")}
    page = f"""<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Skills | Siddhartha Chaturvedi</title>
    <meta name="robots" content="noindex">
    <link rel="canonical" href="{SITE_URL}/#skills">
    <script>
        (function () {{
            var m = {json.dumps(skill_links, separators=(",", ":"))}, h = location.hash.slice(1);
            location.replace('../' + (Object.prototype.hasOwnProperty.call(m, h) ? m[h] : '#skills'));
        }})();
    </script>
    <noscript><meta http-equiv="refresh" content="0; url=../#skills"></noscript>
</head>
<body>
    <p>The skills are on the main page now: <a href="../#skills">prompts.sidc.ai, Skills</a>.</p>
</body>
</html>
"""
    with open(os.path.join(base_dir, SKILLS_DIR, "index.html"), 'w', encoding='utf-8') as f:
        f.write(page)
    print("Wrote skills/index.html (forwards old links)")


def legacy_skill(old, slug, path, source):
    """The file kept at skills/<old>/SKILL.md for a skill folded into <slug>: a valid skill under
    its old name, holding a generated copy of the text that replaced it, with every relative
    link made absolute because the copy does not sit beside the files it names."""
    fields, body = parse_frontmatter(source)
    base = f"{SITE_URL}/{SKILLS_DIR}/{slug}"
    here = os.path.dirname(path)

    def absolute(m):
        target = m.group(1)
        if re.match(r"^(https?:|mailto:|#)", target):
            return m.group(0)
        file, _, anchor = target.partition("#")
        url = f"{base}/{os.path.normpath(os.path.join(here, file)).replace(os.sep, '/')}"
        return f"]({url}{'#' + anchor if anchor else ''})"

    body = re.sub(r"\]\(([^)\s]+)\)", absolute, body)
    body = body.replace(OWN_SKILL_FILE, f"the {slug} skill's [`SKILL.md`]({base}/SKILL.md)")
    what = fields.get("description") or first_sentence(re.sub(r"^#.*\n+", "", body).strip())
    description = f"Moved into {slug}, which replaces it. {what}".replace('"', "'")
    return (f'---\nname: {old}\ndescription: "{description}"\n---\n\n'
            f"> **Moved.** This skill is now part of [{slug}]({base}/SKILL.md). This file is a generated copy of "
            f"[`{SKILLS_DIR}/{slug}/{path}`]({base}/{path}), kept so links to its old address keep working. "
            f"To install the current version, use {base}/SKILL.md or {SITE_URL}/{SKILLS_DIR}/install.md.\n\n"
            f"{body}\n")


def write_legacy_skills(base_dir):
    """Keep every old skill address working on any host and on GitHub, not only where the host
    honours _redirects: skills/<old>/SKILL.md holds a generated copy of the text that replaced it.
    load_skills skips these folders, so they are never listed, zipped or installed."""
    for old, (slug, path) in SKILL_FOLDS.items():
        with open(os.path.join(base_dir, SKILLS_DIR, slug, path), 'r', encoding='utf-8') as f:
            text = legacy_skill(old, slug, path, f.read())
        folder = os.path.join(base_dir, SKILLS_DIR, old)
        extra = sorted(n for n in os.listdir(folder) if n != "SKILL.md" and not n.startswith(".")) if os.path.isdir(folder) else []
        if extra:
            raise SystemExit(f"skills/{old}/ is an old address and should hold only SKILL.md. Move these out: {extra}")
        os.makedirs(folder, exist_ok=True)
        with open(os.path.join(folder, "SKILL.md"), 'w', encoding='utf-8') as f:
            f.write(text)
    print(f"Wrote {len(SKILL_FOLDS)} old skill addresses")


def write_redirects(base_dir):
    """Netlify _redirects. Each old skill's SKILL.md is a real file (write_legacy_skills), which a
    host serves before any redirect, so these rules only catch other paths under an old folder."""
    lines = ["# Generated by build.py.",
             "# The Markdown form of the main page, at a short address.",
             "/ai  /index.md  301",
             "# Old skill folders: SKILL.md is a real file there. Anything else goes to the skill that replaced it."]
    for old, (slug, path) in SKILL_FOLDS.items():
        lines.append(f"/{SKILLS_DIR}/{old}/*  /{SKILLS_DIR}/{slug}/SKILL.md  301")
    with open(os.path.join(base_dir, "_redirects"), 'w', encoding='utf-8') as f:
        f.write("\n".join(lines) + "\n")
    print("Wrote _redirects")


# ═══════════════════════════ Prompts ═══════════════════════════

def category_rank(category):
    try:
        return CATEGORY_ORDER.index(category)
    except ValueError:
        return len(CATEGORY_ORDER)


def load_prompts(base_dir):
    prompts = []
    # Sorted so the generated file is identical from one machine to the next.
    for filename in sorted(os.listdir(base_dir)):
        if not filename.endswith(".md") or filename in ("README.md", "index.md"):
            continue
        with open(os.path.join(base_dir, filename), 'r', encoding='utf-8') as f:
            fields, content = parse_frontmatter(f.read())
        step = fields.get("step", "")
        category = fields.get("category", "")
        prompts.append({
            "filename": filename,
            "type": "prompt",
            "title": create_title(filename),
            "category": category,
            "categoryRank": category_rank(category),
            "level": fields.get("level", ""),
            "link": fields.get("link", ""),
            "mode": fields.get("mode", ""),
            "question": fields.get("question", ""),
            "step": int(step) if step.isdigit() else 0,
            "tags": [tag.strip() for tag in fields.get("tags", "").split(",") if tag.strip()],
            "words": word_count(content),
            "content": content,
        })
    return sorted(prompts, key=lambda p: (p["categoryRank"], p["step"], p["filename"]))


def check_mece(prompts):
    """Stop the build if the library stops being MECE.

    Mutually exclusive: each prompt sits in exactly one known workstream and
    answers one question that no other prompt answers. Steps order the prompts
    inside a workstream, 1..n with no repeats.
    Collectively exhaustive, as far as a build can tell: no workstream is empty.
    Whether a workstream is missing a question is a judgment call, kept in
    grooming/LEDGER.md.
    """
    problems = []
    questions = {}
    steps = {}
    for p in prompts:
        name = p["filename"]
        if p["category"] not in CATEGORY_ORDER:
            problems.append(f"{name}: category '{p['category']}' is not one of the workstreams")
        if not p["question"]:
            problems.append(f"{name}: no question")
        elif p["question"].lower() in questions:
            problems.append(f"{name}: same question as {questions[p['question'].lower()]}")
        else:
            questions[p["question"].lower()] = name
        steps.setdefault(p["category"], []).append(p["step"])
    for category in CATEGORY_ORDER:
        found = sorted(steps.get(category, []))
        if not found:
            problems.append(f"{category}: no prompts")
        elif found != list(range(1, len(found) + 1)):
            problems.append(f"{category}: steps are {found}, expected 1 to {len(found)} with no repeats")
    assert set(MOVES) == set(CATEGORY_ORDER), "every workstream needs a move, and only workstreams"
    if problems:
        raise SystemExit("MECE check failed:\n  " + "\n  ".join(problems))


# ═══════════════════════════ Markdown ═══════════════════════════
# The pages are written out as HTML here, so they read without JavaScript and an agent
# reads the same text a person does. This covers the Markdown the collection uses:
# headings, paragraphs, lists (nested), tables, fenced code, quotes, rules, links, bare
# URLs, code spans, bold and italic. Raw HTML is shown as text, never passed through.

LIST_RE = re.compile(r"^( *)([-*+]|\d{1,9}[.)]) +(\S.*)$")
FENCE_RE = re.compile(r"^( *)(`{3,}|~{3,})\s*([\w+-]*)")
HEADING_RE = re.compile(r"^ {0,3}(#{1,6})\s+(.*?)(?:\s+#+)?\s*$")
RULE_RE = re.compile(r"^ {0,3}([-*_])(?:\s*\1){2,}\s*$")
TABLE_SEP_RE = re.compile(r"^\s*\|?\s*:?-+:?\s*(?:\|\s*:?-+:?\s*)*\|?\s*$")
QUOTE_RE = re.compile(r"^ {0,3}>")


class Markdown:
    """Render one Markdown text. `link` maps each link target to its address on the site,
    `shift` moves headings down (a file shown inside a page starts below the page's own
    headings), and `ids` holds the ids already used on the page."""

    def __init__(self, link=None, shift=0, ids=None):
        self.link = link or (lambda url: url)
        self.shift = shift
        self.ids = ids if ids is not None else set()

    def render(self, text):
        lines = text.replace("\r\n", "\n").expandtabs(4).split("\n")
        return "\n".join(self.blocks(lines, tight=False))

    # ── blocks ──

    def is_table(self, lines, i):
        return ("|" in lines[i] and i + 1 < len(lines) and "-" in lines[i + 1]
                and bool(TABLE_SEP_RE.match(lines[i + 1])))

    def interrupts(self, lines, i):
        """Can this line end a paragraph without a blank line before it?"""
        line = lines[i]
        item = LIST_RE.match(line)
        return bool(HEADING_RE.match(line) or FENCE_RE.match(line) or RULE_RE.match(line)
                    or QUOTE_RE.match(line) or self.is_table(lines, i)
                    or (item and (not item.group(2)[0].isdigit() or item.group(2)[:-1] == "1")))

    def blocks(self, lines, tight):
        out, i, n = [], 0, len(lines)
        while i < n:
            line = lines[i]
            if not line.strip():
                i += 1
                continue
            fence = FENCE_RE.match(line)
            if fence:
                indent, mark, lang = len(fence.group(1)), fence.group(2), fence.group(3)
                code = []
                i += 1
                while i < n and not lines[i].strip().startswith(mark):
                    code.append(lines[i][indent:] if not lines[i][:indent].strip() else lines[i].lstrip())
                    i += 1
                i += 1
                lang_attr = f' class="language-{esc(lang)}"' if lang else ""
                out.append(f"<pre><code{lang_attr}>{html.escape(chr(10).join(code), quote=False)}</code></pre>")
                continue
            heading = HEADING_RE.match(line)
            if heading:
                level = min(6, len(heading.group(1)) + self.shift)
                inner = self.inline(heading.group(2))
                hid = self.unique_id(html.unescape(re.sub(r"<[^>]+>", "", inner)))
                out.append(f'<h{level} id="{hid}">{inner}</h{level}>')
                i += 1
                continue
            if self.is_table(lines, i):
                i = self.table(lines, i, out)
                continue
            if RULE_RE.match(line):
                out.append("<hr>")
                i += 1
                continue
            if QUOTE_RE.match(line):
                quote = []
                while i < n and lines[i].strip() and (QUOTE_RE.match(lines[i]) or not self.interrupts(lines, i)):
                    quote.append(re.sub(r"^ {0,3}> ?", "", lines[i]))
                    i += 1
                out.append("<blockquote>\n" + "\n".join(self.blocks(quote, tight=False)) + "\n</blockquote>")
                continue
            if LIST_RE.match(line):
                i = self.list_block(lines, i, out)
                continue
            para = [line.strip()]
            i += 1
            while i < n and lines[i].strip() and not self.interrupts(lines, i):
                para.append(lines[i].strip())
                i += 1
            text = self.inline("\n".join(para))
            out.append(text if tight else f"<p>{text}</p>")
        return out

    def list_block(self, lines, i, out):
        n = len(lines)
        first = LIST_RE.match(lines[i])
        base = len(first.group(1))
        ordered = first.group(2)[0].isdigit()
        start = int(first.group(2)[:-1]) if ordered else 1
        items, loose = [], False
        while True:
            item = LIST_RE.match(lines[i])
            content_indent = item.start(3)
            body = [item.group(3)]
            i += 1
            blank = False
            while i < n:
                line = lines[i]
                if not line.strip():
                    blank = True
                    body.append("")
                    i += 1
                    continue
                indent = len(line) - len(line.lstrip(" "))
                marker = LIST_RE.match(line)
                if indent >= content_indent or (marker and indent > base):
                    if blank and not marker:
                        loose = True
                    body.append(line[min(indent, content_indent):])
                    blank = False
                    i += 1
                    continue
                if blank or marker or self.interrupts(lines, i):
                    break
                body.append(line.strip())  # a lazy continuation line
                i += 1
            while body and not body[-1].strip():
                body.pop()
            items.append(body)
            if i < n:
                sibling = LIST_RE.match(lines[i])
                if (sibling and len(sibling.group(1)) <= base + 3 and len(sibling.group(1)) < content_indent
                        and sibling.group(2)[0].isdigit() == ordered):
                    loose = loose or blank
                    continue
            break
        tag = "ol" if ordered else "ul"
        start_attr = f' start="{start}"' if ordered and start != 1 else ""
        rendered = ["<li>" + "\n".join(self.blocks(body, tight=not loose)) + "</li>" for body in items]
        out.append(f"<{tag}{start_attr}>\n" + "\n".join(rendered) + f"\n</{tag}>")
        return i

    def cells(self, row):
        row = row.strip()
        if row.startswith("|"):
            row = row[1:]
        if row.endswith("|") and not row.endswith("\\|"):
            row = row[:-1]
        return [cell.strip().replace("\\|", "|") for cell in re.split(r"(?<!\\)\|", row)]

    def table(self, lines, i, out):
        head = self.cells(lines[i])
        aligns = []
        for spec in self.cells(lines[i + 1]):
            if spec.startswith(":") and spec.endswith(":"):
                aligns.append(' style="text-align:center"')
            elif spec.endswith(":"):
                aligns.append(' style="text-align:right"')
            else:
                aligns.append("")
        aligns += [""] * (len(head) - len(aligns))
        i += 2
        rows = []
        while i < len(lines) and lines[i].strip() and "|" in lines[i]:
            cells = self.cells(lines[i])
            rows.append((cells + [""] * len(head))[:len(head)])
            i += 1
        thead = "".join(f"<th{a}>{self.inline(c)}</th>" for c, a in zip(head, aligns))
        tbody = "\n".join("<tr>" + "".join(f"<td{a}>{self.inline(c)}</td>" for c, a in zip(r, aligns)) + "</tr>"
                          for r in rows)
        out.append(f'<div class="table-wrap"><table>\n<thead><tr>{thead}</tr></thead>\n<tbody>\n{tbody}\n</tbody>\n</table></div>')
        return i

    def unique_id(self, text):
        base = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-") or "section"
        hid, k = base, 2
        while hid in self.ids:
            hid, k = f"{base}-{k}", k + 1
        self.ids.add(hid)
        return hid

    # ── inline ──

    def inline(self, text):
        kept = []

        def keep(markup):
            kept.append(markup)
            return f"\x00{len(kept) - 1}\x00"

        def code(match):
            body = match.group(2).replace("\n", " ")
            if len(body) > 2 and body[0] == body[-1] == " " and body.strip():
                body = body[1:-1]
            return keep(f"<code>{html.escape(body, quote=False)}</code>")

        def link(match):
            href = self.link(match.group(2))
            rel = ' rel="noopener"' if href.startswith("http") else ""
            label = self.emphasis(html.escape(match.group(1), quote=False))
            return keep(f'<a href="{esc(href)}"{rel}>{label}</a>')

        def bare(match):
            url, trail = match.group(0), ""
            while url and url[-1] in ".,;:!?'\")":
                if url[-1] == ")" and url.count("(") >= url.count(")"):
                    break
                url, trail = url[:-1], url[-1] + trail
            return keep(f'<a href="{esc(url)}" rel="noopener">{html.escape(url, quote=False)}</a>') + trail

        text = re.sub(r"(`+)(.+?)(?<!`)\1(?!`)", code, text, flags=re.S)
        text = re.sub(r"\\([!-/:-@\[-`{-~])", lambda m: keep(html.escape(m.group(1))), text)
        text = re.sub(r"\[([^\]]+)\]\(<?([^)\s>]+)>?(?:\s+\"[^\"]*\")?\)", link, text)
        text = re.sub(r"(?<![\w\"'(=/])https?://[^\s<>\x00]+", bare, text)
        text = self.emphasis(html.escape(text, quote=False))
        while "\x00" in text:
            text = re.sub(r"\x00(\d+)\x00", lambda m: kept[int(m.group(1))], text)
        return text

    @staticmethod
    def emphasis(text):
        text = re.sub(r"\*\*(?=\S)(.+?)(?<=\S)\*\*", r"<strong>\1</strong>", text, flags=re.S)
        text = re.sub(r"(?<![*\w])\*(?=[^\s*])(.+?)(?<=[^\s*])\*(?![*\w])", r"<em>\1</em>", text, flags=re.S)
        text = re.sub(r"(?<![\w\\])_(?=[^\s_])(.+?)(?<=[^\s_])_(?!\w)", r"<em>\1</em>", text, flags=re.S)
        return text


# ═══════════════════════════ Pages ═══════════════════════════
# One page for people at /, one page per item beside its Markdown file, and the same
# collection for agents at /llms.txt, /index.md and /index.json. Design by Vibe (Mistral),
# December 2026: one paper surface, hairline rules, one accent. assets/app.js only adds
# Copy and opens a skill's file when a link points at it.

ASSETS_DIR = "assets"
FONTS_URL = ("https://fonts.googleapis.com/css2?family=JetBrains+Mono:wght@400;500;600"
             "&family=Public+Sans:ital,wght@0,400..700;1,400..600"
             "&family=Space+Grotesk:wght@400..700&display=swap")
PAGE_TITLE = "Skills and prompts | Siddhartha Chaturvedi"
MODE_LABELS = {"interview": "Interview", "agent": "Agent"}
# Each opens the chat with the text filled in where the chat reads it from the address
# (ChatGPT, Claude, Mistral). app.js copies the text first, so it is there to paste where not.
CHATS = [("ChatGPT", "https://chatgpt.com/?q="), ("Claude", "https://claude.ai/new?q="),
         ("Mistral", "https://chat.mistral.ai/chat?q="), ("Gemini", "https://gemini.google.com/app?q=")]
RESERVED_IDS = {"main", "skills", "prompts", "skills-heading", "prompts-heading", "page-title", "install-label",
                "install-line", "source", "status", "files", "filter-input", "filter-count", "filter-empty",
                "group-all-in-one", "group-coordinate", "group-verify", "group-refine",
                "move-think", "move-discover", "move-size-up", "move-build", "move-sell",
                "move-fund", "move-run", "move-decide"}


def esc(text):
    return html.escape(text or "", quote=True)


def heading_title(item):
    """The item's own '# Title' line if it has one, else a title made from the file name."""
    match = re.search(r"^#\s+(.+)$", item["content"], re.MULTILINE)
    return match.group(1).strip() if match else re.sub(r"^\d+\s*-\s*", "", item["title"])


def without_title(markdown):
    """The page shows the title above the text, so the text's own '# Title' line goes."""
    return re.sub(r"^\s*#\s+[^\n]*\n+", "", markdown, count=1)


def prompt_number(item):
    match = re.match(r"^(\d+)", item["filename"])
    return match.group(1) if match else ""


def plural(n, word):
    return f"{n} {word}" if n == 1 else f"{n} {word}s"


def files_line(skill):
    count = len(skill["files"])
    return "SKILL.md only" if not count else f"SKILL.md + {plural(count, 'file')}"


def stem(prompt):
    return prompt["filename"][:-3]


def prompt_page(prompt):
    return f"{stem(prompt)}.html"


def skill_page(skill):
    return f"{SKILLS_DIR}/{skill['slug']}.html"


def file_anchor(path):
    return "file-" + re.sub(r"[^a-z0-9]+", "-", path.lower()).strip("-")


def asset_url(base_dir, name, root):
    """<root>assets/<name>?v=<content hash>, so a changed file is never served from an old cache."""
    with open(os.path.join(base_dir, ASSETS_DIR, name), "rb") as f:
        digest = hashlib.sha256(f.read()).hexdigest()[:10]
    return f"{root}{ASSETS_DIR}/{name}?v={digest}"


def old_links(skills, prompts):
    """The addresses the one-page site used (#name), mapped to the page that holds each item now."""
    links = {stem(p): prompt_page(p) for p in prompts}
    links.update({f"skill-{s['slug']}": skill_page(s) for s in skills})
    for old, (slug, path) in SKILL_FOLDS.items():
        links[f"skill-{old}"] = f"{SKILLS_DIR}/{slug}.html" + ("" if path == "SKILL.md" else f"#{file_anchor(path)}")
    return links


def prompt_link(prompts):
    """A prompt that links to another prompt's Markdown file links to its page instead."""
    stems = {stem(p) for p in prompts}

    def resolve(url):
        if re.match(r"^(https?:|mailto:|#|/)", url):
            return url
        target, _, anchor = url.partition("#")
        if target.endswith(".md") and target[:-3] in stems:
            return f"{target[:-3]}.html" + (f"#{anchor}" if anchor else "")
        return url
    return resolve


def skill_link(skill, from_path):
    """A link inside a skill to one of its own files opens that file on the skill's page."""
    base = posixpath.dirname(from_path)
    paths = {r["path"] for r in skill["files"]}

    def resolve(url):
        if re.match(r"^(https?:|mailto:|#|/)", url):
            return url
        target, _, anchor = url.partition("#")
        path = posixpath.normpath(posixpath.join(base, target))
        if path == "SKILL.md":
            return f"#{anchor}" if anchor else "#main"
        if path in paths:
            return f"#{file_anchor(path)}"
        return f"{skill['slug']}/{path}"
    return resolve


def page(base_dir, *, root, title, description, canonical, main, og_type="article", alternates=(), head_script=""):
    """Fill template.html. `root` is the way back to the site root from the page: '' or '../'."""
    with open(os.path.join(base_dir, "template.html"), "r", encoding="utf-8") as f:
        out = f.read()
    links = "\n  ".join(f'<link rel="alternate" type="{t}" href="{esc(h)}" title="{esc(label)}">'
                        for t, h, label in alternates)
    values = {
        "TITLE": esc(title),
        "DESCRIPTION": esc(description),
        "CANONICAL": esc(canonical),
        "OG_TYPE": og_type,
        "ALTERNATES": links,
        "HEAD_SCRIPT": head_script,
        "FONTS_URL": esc(FONTS_URL),
        "CSS_URL": esc(asset_url(base_dir, "site.css", root)),
        "JS_URL": esc(asset_url(base_dir, "app.js", root)),
        "HOME": root or "./",
        "MAIN": main,
    }
    for key, value in values.items():
        out = out.replace("{{ " + key + " }}", value)
    leftover = re.findall(r"\{\{ [A-Z_]+ \}\}", out)
    assert not leftover, f"unfilled placeholders: {leftover}"
    return out


# ── the index ──

def slug_id(prefix, label):
    return f"{prefix}-" + re.sub(r"[^a-z0-9]+", "-", label.lower()).strip("-")


def skill_row(s, idx):
    search = " ".join([s["title"], s["question"], s["category"], s["description"], s["slug"]]).lower()
    return f"""          <li class="row" data-search="{esc(search)}">
            <span class="row-num">{idx:02d}</span>
            <div class="row-main">
              <div class="row-top">
                <span class="row-name">{esc(s['title'])}</span>
                <span class="row-meta">{files_line(s)} · {s['words']:,} words</span>
              </div>
              <a class="row-q" href="{esc(skill_page(s))}">{esc(s['question'])}</a>
            </div>
            <a class="btn btn-small" href="{esc(s['zip'])}" download aria-label="Download {esc(s['slug'])}.zip">Download .zip</a>
          </li>"""


def open_in(text_id, what):
    """The Open in a chat menu for the element that holds the text."""
    links = "\n".join(f'            <a href="{esc(url.split("?")[0])}" data-chat="{esc(url)}" target="_blank" rel="noopener">{name}</a>'
                      for name, url in CHATS)
    return f"""<details class="open-in" data-text="{text_id}">
          <summary class="btn">Open in a chat</summary>
          <div class="open-in-menu">
            <p class="open-in-note">Copies {what} first, then opens the chat.</p>
{links}
          </div>
        </details>"""


def prompt_row(p):
    title = heading_title(p)
    num = prompt_number(p)
    meta = [f"Prompt #{num}", MODE_LABELS.get(p["mode"], ""), p["level"], f"{p['words']:,} words"]
    search = " ".join([title, p["question"], MOVES[p["category"]][0], p["category"], num, p["level"], " ".join(p["tags"])]).lower()
    return f"""          <li class="row" data-search="{esc(search)}">
            <span class="row-num">{p['step']:02d}</span>
            <div class="row-main">
              <div class="row-top">
                <span class="row-name">{esc(title)}</span>
                <span class="row-meta">{' · '.join(esc(m) for m in meta if m)}</span>
              </div>
              <a class="row-q" href="{esc(prompt_page(p))}">{esc(p['question'])}</a>
            </div>
            <a class="row-arrow" href="{esc(prompt_page(p))}" aria-hidden="true" tabindex="-1">&rarr;</a>
          </li>"""


def index_main(skills, prompts):
    groups = []
    skill_nav = []
    running_idx = 0
    for name, desc in SKILL_GROUPS:
        gid = slug_id("group", name)
        members = [s for s in skills if s["category"] == name]
        rows = []
        for s in members:
            running_idx += 1
            rows.append(skill_row(s, running_idx))
        skill_nav.append(f'            <li><a href="#{gid}"><span>{esc(name)}</span><b>{len(members)}</b></a></li>')
        groups.append(f"""      <div class="group" id="{gid}">
        <div class="group-head">
          <h3>{esc(name)}</h3>
          <p>{esc(desc)}</p>
          <span class="group-count">{plural(len(members), 'skill')}</span>
        </div>
        <ul class="rows">
{chr(10).join(rows)}
        </ul>
      </div>""")
    moves = []
    move_nav = []
    for m_idx, category in enumerate(CATEGORY_ORDER, 1):
        verb, desc = MOVES[category]
        mid = slug_id("move", verb)
        members = [p for p in prompts if p["category"] == category]
        rows = "\n".join(prompt_row(p) for p in members)
        move_nav.append(f'            <li><a href="#{mid}"><span><i>{m_idx:02d}</i> {esc(verb)}</span><b>{len(members)}</b></a></li>')
        moves.append(f"""      <div class="move" id="{mid}">
        <div class="move-head">
          <span class="move-step" aria-hidden="true">Move {m_idx:02d}</span>
          <h3>{esc(verb)}</h3>
          <p>{esc(desc)}</p>
          <span class="move-count">{plural(len(members), 'prompt')}</span>
        </div>
        <ul class="rows">
{rows}
        </ul>
      </div>""")
    n_groups, n_moves = len(SKILL_GROUPS), len(CATEGORY_ORDER)
    return f"""      <section class="hero" aria-labelledby="page-title">
        <div class="hero-copy">
          <p class="kicker">Open toolkit by Siddhartha Chaturvedi</p>
          <h1 id="page-title">Skills and prompts<span>.</span></h1>
          <p class="lede">For executives, MBA students, startup operators and people who run AI agents. A <strong>skill</strong> is a folder you install once; your agent uses it whenever the job comes up. A <strong>prompt</strong> is text you paste in for one task. Each answers one question.</p>
          <p class="counts">
            <a href="#skills">{plural(len(skills), 'skill')} · {n_groups} groups</a>
            <span class="sep" aria-hidden="true">/</span>
            <a href="#prompts">{plural(len(prompts), 'prompt')} · {n_moves} moves</a>
          </p>
        </div>
        <div class="install-strip">
          <div class="install-text">
            <p class="kicker" id="install-label">For agents: install every skill with one line</p>
            <code id="install-line">{esc(install_line())}</code>
          </div>
          <div class="install-actions">
            <button class="btn btn-primary" type="button" data-copy="install-line" aria-describedby="install-label"><span class="btn-label">Copy line</span></button>
            {open_in("install-line", "the line")}
          </div>
        </div>
      </section>

      <div class="catalog">
        <aside class="wayfinder" aria-label="Jump to group or move">
          <div class="finder-box">
            <label class="finder-label" for="filter-input">Find a skill or prompt</label>
            <div class="finder-input-wrap">
              <input id="filter-input" class="finder-input" type="search" placeholder="Filter 49 skills &amp; prompts" autocomplete="off">
              <kbd class="finder-kbd" aria-hidden="true">/</kbd>
            </div>
            <p class="finder-count" id="filter-count" aria-live="polite">{len(skills)} skills · {len(prompts)} prompts</p>
          </div>
          <div class="wayfinder-groups">
            <div class="wayfinder-block">
              <a class="wayfinder-head" href="#skills">Skills <span>{len(skills)}</span></a>
              <ul class="wayfinder-list">
{chr(10).join(skill_nav)}
              </ul>
            </div>
            <div class="wayfinder-block">
              <a class="wayfinder-head" href="#prompts">Prompts · 8 moves <span>{len(prompts)}</span></a>
              <ol class="wayfinder-list">
{chr(10).join(move_nav)}
              </ol>
            </div>
          </div>
        </aside>

        <div class="catalog-body">
          <section id="skills" class="section" aria-labelledby="skills-heading">
            <div class="section-head">
              <h2 id="skills-heading">Skills</h2>
              <p class="section-sub">{plural(len(skills), 'skill')} in {n_groups} groups. Install once, or download any folder as a zip.</p>
            </div>
{chr(10).join(groups)}
          </section>

          <section id="prompts" class="section" aria-labelledby="prompts-heading">
            <div class="section-head">
              <h2 id="prompts-heading">Prompts</h2>
              <p class="section-sub">{plural(len(prompts), 'prompt')} in {n_moves} moves, in the order a venture meets them. Each answers one question.</p>
            </div>
{chr(10).join(moves)}
          </section>

          <p class="filter-empty" id="filter-empty" hidden>No skills or prompts match that filter.</p>
        </div>
      </div>"""


# ── one item ──

def pager_nav(items, idx, href_fn, title_fn, kicker_fn, root=""):
    prev_item = items[idx - 1] if idx > 0 else None
    next_item = items[idx + 1] if idx + 1 < len(items) else None
    if not prev_item and not next_item:
        return ""
    cells = []
    if prev_item:
        cells.append(f'<a class="pager-link pager-prev" href="{esc(root + href_fn(prev_item))}">'
                     f'<span class="pager-dir">&larr; Previous · {esc(kicker_fn(prev_item))}</span>'
                     f'<strong>{esc(title_fn(prev_item))}</strong></a>')
    else:
        cells.append('<span></span>')
    if next_item:
        cells.append(f'<a class="pager-link pager-next" href="{esc(root + href_fn(next_item))}">'
                     f'<span class="pager-dir">Next · {esc(kicker_fn(next_item))} &rarr;</span>'
                     f'<strong>{esc(title_fn(next_item))}</strong></a>')
    return f'\n      <nav class="item-pager" aria-label="Adjacent items">{"".join(cells)}</nav>'


def prompt_main(p, prompts):
    verb = MOVES[p["category"]][0]
    mid = slug_id("move", verb)
    kicker = [verb, f"Step {p['step']}", f"Prompt #{prompt_number(p)}", p["level"], MODE_LABELS.get(p["mode"], "")]
    meta = f"{p['words']:,} words" + (" · " + ", ".join(p["tags"]) if p["tags"] else "")
    body = Markdown(link=prompt_link(prompts), ids=set(RESERVED_IDS)).render(without_title(p["content"]))
    idx = prompts.index(p)
    pager = pager_nav(prompts, idx, prompt_page, heading_title, lambda x: MOVES[x["category"]][0])
    return f"""      <div class="item-shell">
      <nav class="crumbs" aria-label="Breadcrumb"><a href="./#prompts">All prompts</a> <span aria-hidden="true">/</span> <a href="./#{mid}">{esc(verb)}</a></nav>

      <header class="item-head">
        <p class="kicker">{' · '.join(esc(k) for k in kicker if k)}</p>
        <h1>{esc(heading_title(p))}</h1>
        <p class="item-question">{esc(p['question'])}</p>
        <p class="item-meta">{esc(meta)}</p>
      </header>

      <div class="actions">
        <button class="btn btn-primary" type="button" data-copy="source"><span class="btn-label">Copy prompt</span></button>
        {open_in("source", "the prompt")}
        <a class="btn" href="{esc(p['filename'])}">Markdown</a>
        <a class="btn" href="{esc(REPO_URL)}/blob/main/{esc(p['filename'])}" rel="noopener">Source</a>
      </div>

      <article class="article">
{body}
      </article>{pager}
      <textarea id="source" hidden readonly aria-hidden="true">{esc(p['content'])}</textarea>
      </div>"""


def skill_main(s, skills):
    ids = set(RESERVED_IDS)
    gid = slug_id("group", s["category"])
    body = Markdown(link=skill_link(s, "SKILL.md"), ids=ids).render(without_title(s["content"]))
    panels = []
    for record in s["files"]:
        path = record["path"]
        if path.endswith(".md"):
            _, clean_md = parse_frontmatter(record["content"])
            inner = Markdown(link=skill_link(s, path), shift=2, ids=ids).render(clean_md)
        else:
            inner = f"<pre><code>{html.escape(record['content'] or 'Not a text file. It is in the zip.', quote=False)}</code></pre>"
        panels.append(f"""        <details class="file-panel" id="{file_anchor(path)}">
          <summary><code>{esc(path)}</code><a class="file-raw" href="{esc(s['slug'])}/{esc(path)}" aria-label="{esc(path)}, raw file">Raw</a></summary>
          <div class="file-body">
{inner}
          </div>
        </details>""")
    files = ""
    if panels:
        files = f"""
        <section class="files" aria-labelledby="files">
          <h2 id="files">Files in this skill</h2>
          <p>Keep these beside <code>SKILL.md</code>, at the same paths. The zip has them all.</p>
{chr(10).join(panels)}
        </section>"""
    idx = skills.index(s)
    pager = pager_nav(skills, idx, lambda x: f"{x['slug']}.html", lambda x: x["title"], lambda x: x["category"])
    return f"""      <div class="item-shell">
      <nav class="crumbs" aria-label="Breadcrumb"><a href="../#skills">All skills</a> <span aria-hidden="true">/</span> <a href="../#{gid}">{esc(s['category'])}</a></nav>

      <header class="item-head">
        <p class="kicker">Skill · {esc(s['category'])}</p>
        <h1>{esc(s['title'])}</h1>
        <p class="item-question">{esc(s['question'])}</p>
        <p class="item-meta">{files_line(s)} · {s['words']:,} words</p>
      </header>

      <div class="actions">
        <a class="btn btn-primary" href="{esc(s['slug'])}.zip" download>Download .zip</a>
        <button class="btn" type="button" data-copy="source"><span class="btn-label">Copy SKILL.md</span></button>
        <a class="btn" href="{esc(s['slug'])}/SKILL.md">Markdown</a>
        <a class="btn" href="{esc(s['link'])}" rel="noopener">Source</a>
      </div>
      <p class="install-note">Unzip it into <code>~/.claude/skills/</code> for every project, or <code>.claude/skills/</code> for one. Any agent that reads SKILL.md can load the folder as is. To install every skill at once, give your agent the line on the <a href="../">main page</a>.</p>

      <article class="article">
{body}
{files}
      </article>{pager}
      <textarea id="source" hidden readonly aria-hidden="true">{esc(s['source'])}</textarea>
      </div>"""


# ── for agents ──

def catalog(skills, prompts):
    """index.json: every item with its full text and every address it has."""
    def skill(s):
        base = f"{SITE_URL}/{SKILLS_DIR}/{s['slug']}"
        return {"id": s["slug"], "kind": "skill", "group": s["category"], "question": s["question"],
                "title": s["title"], "description": s["description"], "words": s["words"],
                "page": f"{SITE_URL}/{skill_page(s)}", "raw": f"{base}/SKILL.md", "zip": f"{SITE_URL}/{s['zip']}",
                "source": s["link"], "files": [f"{base}/{r['path']}" for r in s["files"]], "content": s["source"]}

    def prompt(p):
        return {"id": stem(p), "kind": "prompt", "number": prompt_number(p), "title": heading_title(p),
                "question": p["question"], "move": MOVES[p["category"]][0], "workstream": p["category"],
                "level": p["level"], "mode": p["mode"] or "chat", "tags": p["tags"], "words": p["words"],
                "page": f"{SITE_URL}/{prompt_page(p)}", "raw": f"{SITE_URL}/{p['filename']}",
                "source": f"{REPO_URL}/blob/main/{p['filename']}", "content": p["content"]}

    return {"name": "Skills and prompts", "by": "Siddhartha Chaturvedi", "url": f"{SITE_URL}/",
            "install": install_line(), "install_guide": f"{SITE_URL}/{SKILLS_DIR}/install.md",
            "skills": [skill(s) for s in skills], "prompts": [prompt(p) for p in prompts]}


def index_markdown(skills, prompts):
    """index.md: the main page as Markdown, every address written out."""
    lines = ["# Skills and prompts", "",
             "A free collection by Siddhartha Chaturvedi for executives, MBA students, startup operators and people who run AI agents. "
             "A skill is a folder you install once; your agent uses it whenever the job comes up. "
             "A prompt is text you paste in for one task. Each answers one question.", "",
             f"- Page for people: {SITE_URL}/",
             f"- Everything with its full text: {SITE_URL}/index.json",
             f"- Short index for agents: {SITE_URL}/llms.txt", "",
             "## Install every skill", "", "Give your agent this line:", "", f"> {install_line()}", "",
             "## Skills", "",
             f"{plural(len(skills), 'skill')} in {len(SKILL_GROUPS)} groups. Each is a folder with a SKILL.md, and each downloads as one zip.", ""]
    for name, desc in SKILL_GROUPS:
        lines += [f"### {name}", "", f"{desc}.", ""]
        for s in (s for s in skills if s["category"] == name):
            base = f"{SITE_URL}/{SKILLS_DIR}/{s['slug']}"
            lines += [f"- **{s['question']}** {s['title']}. {files_line(s)}, {s['words']:,} words.",
                      f"  Page: {SITE_URL}/{skill_page(s)}", f"  SKILL.md: {base}/SKILL.md", f"  Zip: {SITE_URL}/{s['zip']}"]
        lines.append("")
    lines += ["## Prompts", "",
              f"{plural(len(prompts), 'prompt')} in {len(CATEGORY_ORDER)} moves, in the order a venture meets them.", ""]
    for category in CATEGORY_ORDER:
        verb, desc = MOVES[category]
        lines += [f"### {verb}", "", f"{desc}.", ""]
        for p in (p for p in prompts if p["category"] == category):
            facts = ", ".join(x for x in [MODE_LABELS.get(p["mode"], ""), p["level"], f"{p['words']:,} words"] if x)
            lines += [f"- **#{prompt_number(p)} {p['question']}** {heading_title(p)}. {facts}.",
                      f"  Page: {SITE_URL}/{prompt_page(p)}", f"  Markdown: {SITE_URL}/{p['filename']}"]
        lines.append("")
    return "\n".join(lines)


def llms_txt(skills, prompts):
    """llms.txt, in the llmstxt.org form: what the site is, then a link to each item's Markdown."""
    lines = ["# Skills and prompts by Siddhartha Chaturvedi", "",
             f"> {plural(len(skills), 'agent skill')} in {len(SKILL_GROUPS)} groups and {plural(len(prompts), 'prompt')} in "
             f"{len(CATEGORY_ORDER)} moves, for strategy, product, go-to-market, finance, org design and work with AI agents. "
             "Every item is a plain Markdown file.", "",
             f"To install every skill, read {SITE_URL}/{SKILLS_DIR}/install.md and follow it.", "",
             "## Indexes", "",
             f"- [index.json]({SITE_URL}/index.json): every skill and prompt with its full text",
             f"- [index.md]({SITE_URL}/index.md): the collection as one Markdown index, with every page, file and zip",
             f"- [Install guide]({SITE_URL}/{SKILLS_DIR}/install.md): how an agent installs the skills and fits them to a person", "",
             "## Skills", ""]
    for s in skills:
        lines.append(f"- [{s['slug']}]({SITE_URL}/{SKILLS_DIR}/{s['slug']}/SKILL.md): {s['question']} "
                     f"{s['category']}. Zip: {SITE_URL}/{s['zip']}")
    lines += ["", "## Prompts", ""]
    for p in prompts:
        facts = ", ".join(x for x in [MOVES[p["category"]][0], MODE_LABELS.get(p["mode"], ""), p["level"]] if x)
        lines.append(f"- [{prompt_number(p)} {heading_title(p)}]({SITE_URL}/{p['filename']}): {p['question']} {facts}.")
    return "\n".join(lines) + "\n"


# ── checks ──

def check_pages(base_dir, pages, also=()):
    """Stop the build if a page links to a file that is not there, or to an id it does not have.
    also: files this build is about to write."""
    problems = []
    for rel, text in pages.items():
        here = posixpath.dirname(rel)
        ids = set(re.findall(r'\sid="([^"]+)"', text))
        for target in re.findall(r'\s(?:href|src)="([^"]+)"', text):
            target = html.unescape(target)
            if re.match(r"^(https?:|mailto:|data:)", target):
                continue
            path, _, anchor = target.partition("#")
            path = path.split("?")[0]
            if not path:
                if anchor and anchor not in ids:
                    problems.append(f"{rel}: links to #{anchor}, which is not on the page")
                continue
            resolved = posixpath.normpath(posixpath.join(here, path))
            full = os.path.join(base_dir, resolved)
            if os.path.isdir(full):
                full = os.path.join(full, "index.html")
            if resolved not in pages and resolved not in also and not os.path.isfile(full):
                problems.append(f"{rel}: links to {target}, which is not a file")
            elif anchor and resolved in pages and anchor not in set(re.findall(r'\sid="([^"]+)"', pages[resolved])):
                problems.append(f"{rel}: links to {target}, which has no #{anchor}")
    if problems:
        raise SystemExit("Page check failed:\n  " + "\n  ".join(problems))


def check_stale(base_dir, prompts):
    """A prompt page with no prompt beside it is left from a renamed prompt. Say so; never delete."""
    live = {prompt_page(p) for p in prompts}
    stale = [f for f in os.listdir(base_dir) if re.match(r"^\d+_.*\.html$", f) and f not in live]
    if stale:
        raise SystemExit("These pages have no prompt any more. Move them out of the repo, then build again:\n  "
                         + "\n  ".join(sorted(stale)))


def build_site():
    base_dir = os.path.dirname(os.path.abspath(__file__))

    prompts = load_prompts(base_dir)
    check_mece(prompts)
    sync_megaskill(base_dir)
    skills = load_skills(base_dir)
    check_skills(base_dir, skills)
    check_stale(base_dir, prompts)
    print(f"Found {len(prompts)} prompts and {len(skills)} skills.")

    write_skill_zips(base_dir, skills)
    write_install_guide(base_dir, skills)
    links = old_links(skills, prompts)
    write_skills_forward(base_dir, links)
    write_legacy_skills(base_dir)
    write_redirects(base_dir)

    description = (f"A free collection by Siddhartha Chaturvedi: {len(skills)} agent skills in {len(SKILL_GROUPS)} groups, "
                   f"and {len(prompts)} prompts in {len(CATEGORY_ORDER)} moves for strategy, product, go-to-market, finance and org design.")
    # The one-page site used #name addresses. Send each to the page that holds that item now.
    links_json = json.dumps(links, separators=(",", ":"))
    forward = ("<script>(function(){var m=" + links_json + ",h=location.hash.slice(1);"
               "try{h=decodeURIComponent(h)}catch(e){}"
               "if(Object.prototype.hasOwnProperty.call(m,h))location.replace(m[h]);})();</script>")
    pages = {"index.html": page(base_dir, root="", title=PAGE_TITLE, description=description, canonical=f"{SITE_URL}/",
                                main=index_main(skills, prompts), og_type="website", head_script=forward,
                                alternates=[("text/markdown", "index.md", "This page as Markdown"),
                                            ("application/json", "index.json", "Every item with its full text")])}
    for p in prompts:
        pages[prompt_page(p)] = page(
            base_dir, root="", title=f"{heading_title(p)} | Siddhartha Chaturvedi",
            description=f"{p['question']} Prompt {prompt_number(p)} in a free collection of skills and prompts by Siddhartha Chaturvedi.",
            canonical=f"{SITE_URL}/{prompt_page(p)}", main=prompt_main(p, prompts),
            alternates=[("text/markdown", p["filename"], "This prompt as Markdown")])
    for s in skills:
        pages[skill_page(s)] = page(
            base_dir, root="../", title=f"{s['title']} | Siddhartha Chaturvedi",
            description=f"{s['question']} {first_sentence(s['description'])}",
            canonical=f"{SITE_URL}/{skill_page(s)}", main=skill_main(s, skills),
            alternates=[("text/markdown", f"{s['slug']}/SKILL.md", "This skill as Markdown")])

    machine = {"index.md": index_markdown(skills, prompts), "llms.txt": llms_txt(skills, prompts),
               "index.json": json.dumps(catalog(skills, prompts), ensure_ascii=False, indent=1) + "\n"}
    for rel, text in {**pages, **machine}.items():
        assert not re.search(r"[–—]", text), f"{rel}: no en or em dashes"
    check_pages(base_dir, pages, also=set(machine))

    for rel, text in {**pages, **machine}.items():
        with open(os.path.join(base_dir, rel), "w", encoding="utf-8") as f:
            f.write(text)
    print(f"Wrote index.html, {len(prompts)} prompt pages, {len(skills)} skill pages")
    print("Wrote index.md, index.json, llms.txt")
    print("Moves: " + ", ".join(MOVES[c][0] for c in CATEGORY_ORDER))
    print("Skill groups: " + ", ".join(name for name, _ in SKILL_GROUPS))


if __name__ == "__main__":
    build_site()
