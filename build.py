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

# ── Skills: three groups. Every skill sits in exactly one and answers one question. ──
# This is site metadata, kept here so each SKILL.md keeps only the standard frontmatter.
# check_skills() stops the build if a skill folder is missing from this table, or the
# table names a skill that has no folder.
SKILL_GROUPS = [
    ("Coordinate", "Give every agent the context, and move work between them"),
    ("Verify", "Test instructions and claims before anyone relies on them"),
    ("Refine", "Make the writing plain and the collection lean"),
]

SKILL_INDEX = {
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


def site_links(markdown, slug, path):
    """Point a skill file's relative links at the site root, where the page shows it.

    `path` is the file's place inside the skill, so a link from references/a.md to b.md
    becomes skills/<slug>/references/b.md. Links that leave the skill are left alone."""
    base = posixpath.dirname(path)

    def fix(match):
        target = match.group(1)
        if re.match(r"^(https?:|mailto:|#|/)", target):
            return match.group(0)
        file_part, _, anchor = target.partition("#")
        resolved = posixpath.normpath(posixpath.join(base, file_part))
        if resolved.startswith(".."):
            return match.group(0)
        return f"]({SKILLS_DIR}/{slug}/{resolved}{'#' + anchor if anchor else ''})"

    return re.sub(r"\]\(([^)\s]+)\)", fix, markdown)


def local_links(markdown):
    """Relative link targets in a Markdown text: the files a skill points its reader at."""
    targets = re.findall(r"\]\(([^)\s]+)\)", markdown)
    return [t.split("#")[0] for t in targets if not re.match(r"^(https?:|mailto:|#)", t) and t.split("#")[0]]


# ═══════════════════════════ Skills ═══════════════════════════

def load_skills(base_dir):
    """Read every skills/<name>/ folder into a site record: SKILL.md plus every file beside it."""
    skills = []
    skills_dir = os.path.join(base_dir, SKILLS_DIR)
    group_rank = {name: i for i, (name, _) in enumerate(SKILL_GROUPS)}

    for slug in sorted(os.listdir(skills_dir)):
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

        # On the page a skill is shown from the site root, so links to its own files need the folder.
        # The zip is built from the files on disk, so this changes only what the page shows.
        content = site_links(body, slug, "SKILL.md")
        for record in files:
            if record["path"].endswith(".md"):
                record["content"] = site_links(record["content"], slug, record["path"])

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
            "content": content,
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


def write_skills_forward(base_dir):
    """skills/index.html used to be its own page. It now forwards to the Skills section,
    keeping a link to one skill pointed at that skill. The main page resolves old skill names."""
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
            var hash = location.hash.replace('#', '');
            location.replace('../#' + (hash.indexOf('skill-') === 0 ? hash : 'skills'));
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
    print("Wrote skills/index.html (forwards to /#skills)")


def write_redirects(base_dir):
    """Netlify _redirects: an old raw link to a skill that was folded into another goes to the
    file its text lives in now. Anything else under the old folder goes to the new skill."""
    lines = ["# Generated by build.py. Skills folded into another skill send old links to where their text lives now."]
    for old, (slug, path) in SKILL_FOLDS.items():
        lines.append(f"/{SKILLS_DIR}/{old}/SKILL.md  /{SKILLS_DIR}/{slug}/{path}  301")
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
        if not filename.endswith(".md") or filename == "README.md":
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


# ═══════════════════════════ Page ═══════════════════════════
# The index is written out in full here, so it reads without JavaScript. assets/app.js
# filters it and opens one item at a time from the data block at the end of the page.

ASSETS_DIR = "assets"
MARKED_URL = "https://cdn.jsdelivr.net/npm/marked@18.4.0/lib/marked.umd.js"
LEVELS = ["Beginner", "Intermediate", "Advanced"]
MODE_BADGES = {"interview": ("Interview", "badge-interview"), "agent": ("Agent", "badge-agent")}


def esc(text):
    return html.escape(text or "", quote=True)


def hash_of(item):
    """The address of one item on the page: #skill-<name> for a skill, #<file name> for a prompt."""
    return item["filename"][:-3]


def heading_title(item):
    """The item's own '# Title' line if it has one, else a title made from the file name."""
    match = re.search(r"^#\s+(.+)$", item["content"], re.MULTILINE)
    return match.group(1).strip() if match else re.sub(r"^\d+\s*-\s*", "", item["title"])


def prompt_number(item):
    match = re.match(r"^(\d+)", item["filename"])
    return match.group(1) if match else ""


def plural(n, word):
    return f"{n} {word}" if n == 1 else f"{n} {word}s"


def files_line(skill):
    count = len(skill["files"])
    return "SKILL.md only" if not count else f"SKILL.md + {plural(count, 'file')}"


def skill_card(s):
    return f"""<article class="card" data-id="{esc(hash_of(s))}" data-kind="skill" data-group="{esc(s['category'])}">
            <h4 class="card-question"><a href="#{esc(hash_of(s))}">{esc(s['question'])}</a></h4>
            <p class="card-name">{esc(s['title'])}</p>
            <p class="card-what">{esc(first_sentence(s['description']))}</p>
            <div class="card-foot">
              <p class="card-meta">{files_line(s)} · {s['words']:,} words</p>
              <a class="btn btn-small" href="{esc(s['zip'])}" download aria-label="Download {esc(s['slug'])}.zip">Download .zip</a>
            </div>
          </article>"""


def prompt_card(p):
    badges = ""
    if p["mode"] in MODE_BADGES:
        label, cls = MODE_BADGES[p["mode"]]
        badges += f'<span class="badge {cls}">{label}</span>'
    if p["level"]:
        badges += f'<span class="badge">{esc(p["level"])}</span>'
    return f"""<article class="card" data-id="{esc(hash_of(p))}" data-kind="prompt" data-group="{esc(p['category'])}" data-level="{esc(p['level'])}">
            <div class="card-top"><span class="card-num">#{prompt_number(p)}</span>{badges}</div>
            <h4 class="card-question"><a href="#{esc(hash_of(p))}">{esc(p['question'])}</a></h4>
            <p class="card-name">{esc(heading_title(p))}</p>
            <div class="card-foot"><p class="card-meta">{p['words']:,} words</p></div>
          </article>"""


def skill_groups_html(skills):
    out = []
    for name, desc in SKILL_GROUPS:
        cards = "\n          ".join(skill_card(s) for s in skills if s["category"] == name)
        out.append(f"""<div class="group" data-group="{esc(name)}">
        <div class="group-head">
          <h3>{esc(name)}</h3>
          <p>{esc(desc)}</p>
        </div>
        <div class="skill-grid">
          {cards}
        </div>
      </div>""")
    return "\n\n      ".join(out)


def moves_html(prompts):
    out = []
    for category in CATEGORY_ORDER:
        verb, desc = MOVES[category]
        cards = "\n          ".join(prompt_card(p) for p in prompts if p["category"] == category)
        out.append(f"""<div class="move" data-group="{esc(category)}">
        <div class="move-head">
          <h3>{esc(verb)}</h3>
          <p class="move-what">{esc(desc)}</p>
          <p class="move-cat">{esc(category)}</p>
        </div>
        <div class="prompt-grid">
          {cards}
        </div>
      </div>""")
    return "\n\n      ".join(out)


def filter_options():
    skills = "".join(f'<option value="{esc(name)}">{esc(name)}</option>' for name, _ in SKILL_GROUPS)
    moves = "".join(f'<option value="{esc(c)}">{esc(MOVES[c][0])}</option>' for c in CATEGORY_ORDER)
    return (f'<option value="all">All</option><optgroup label="Skill groups">{skills}</optgroup>'
            f'<optgroup label="Moves">{moves}</optgroup>')


def level_chips(prompts):
    present = [level for level in LEVELS if any(p["level"] == level for p in prompts)]
    chips = ['<button class="chip" type="button" data-level="all" aria-pressed="true">All levels</button>']
    chips += [f'<button class="chip" type="button" data-level="{esc(l)}" aria-pressed="false">{esc(l)}</button>' for l in present]
    return "\n            ".join(chips)


def asset_url(base_dir, name):
    """assets/<name>?v=<content hash>, so a changed file is never served from an old cache."""
    with open(os.path.join(base_dir, ASSETS_DIR, name), "rb") as f:
        digest = hashlib.sha256(f.read()).hexdigest()[:10]
    return f"{ASSETS_DIR}/{name}?v={digest}"


def page_data(skills, prompts):
    """What app.js needs to open one item: its text, its files and its place in the order."""
    items = []
    for s in skills:
        items.append({"id": hash_of(s), "kind": "skill", "slug": s["slug"], "title": s["title"],
                      "question": s["question"], "group": s["category"], "groupLabel": s["category"],
                      "description": s["description"], "words": s["words"], "filesLine": files_line(s),
                      "zip": s["zip"], "link": s["link"], "content": s["content"], "source": s["source"],
                      "files": s["files"]})
    for p in prompts:
        items.append({"id": hash_of(p), "kind": "prompt", "number": prompt_number(p), "title": heading_title(p),
                      "question": p["question"], "group": p["category"], "groupLabel": MOVES[p["category"]][0],
                      "level": p["level"], "mode": p["mode"] or "chat", "tags": p["tags"], "words": p["words"],
                      "link": f"{REPO_URL}/blob/main/{p['filename']}", "content": p["content"], "source": p["content"]})
    aliases = {old: {"id": f"skill-{slug}", "file": path} for old, (slug, path) in SKILL_FOLDS.items()}
    return {"items": items, "aliases": aliases, "install": install_line()}


def build_site():
    base_dir = os.path.dirname(os.path.abspath(__file__))

    prompts = load_prompts(base_dir)
    check_mece(prompts)
    skills = load_skills(base_dir)
    check_skills(base_dir, skills)
    print(f"Found {len(prompts)} prompts and {len(skills)} skills.")

    write_skill_zips(base_dir, skills)
    write_install_guide(base_dir, skills)
    write_skills_forward(base_dir)
    write_redirects(base_dir)

    n_groups, n_moves = len(SKILL_GROUPS), len(CATEGORY_ORDER)
    values = {
        "PAGE_TITLE": "Skills and prompts | Siddhartha Chaturvedi",
        "PAGE_DESCRIPTION": (f"A free collection by Siddhartha Chaturvedi: {len(skills)} agent skills in {n_groups} groups, "
                             f"and {len(prompts)} prompts in {n_moves} moves for strategy, product, go-to-market, finance and org design."),
        "PAGE_URL": f"{SITE_URL}/",
        "CSS_URL": asset_url(base_dir, "site.css"),
        "JS_URL": asset_url(base_dir, "app.js"),
        "MARKED_URL": MARKED_URL,
        "SKILLS_KICKER": f"{plural(len(skills), 'skill')} · {n_groups} groups",
        "PROMPTS_KICKER": f"{plural(len(prompts), 'prompt')} · {n_moves} moves",
        "SKILLS_SUB": f"{plural(len(skills), 'skill')} in {n_groups} groups. Install once, download as a zip.",
        "PROMPTS_SUB": f"{plural(len(prompts), 'prompt')} in {n_moves} moves, in the order a venture meets them. Each answers one question.",
        "INSTALL_LINE": esc(install_line()),
        "FILTER_OPTIONS": filter_options(),
        "LEVEL_CHIPS": level_chips(prompts),
        "TOTAL": str(len(skills) + len(prompts)),
        "SKILL_GROUPS_HTML": skill_groups_html(skills),
        "MOVES_HTML": moves_html(prompts),
        # Escape "</" so text inside a prompt or skill can never close the data script tag.
        "PAGE_DATA": json.dumps(page_data(skills, prompts), ensure_ascii=False).replace("</", "<\\/"),
    }
    copy = json.dumps({k: v for k, v in values.items() if k != "PAGE_DATA"}, ensure_ascii=False)
    assert not re.search(r"[–—]", copy), "no en or em dashes in page copy"

    with open(os.path.join(base_dir, "template.html"), 'r', encoding='utf-8') as f:
        page = f.read()
    for key, value in values.items():
        page = page.replace("{{ " + key + " }}", value)
    leftover = re.findall(r"\{\{ [A-Z_]+ \}\}", page)
    assert not leftover, f"unfilled placeholders: {leftover}"
    assert not re.search(r"[–—]", page.split('<script id="page-data"')[0]), "no en or em dashes in the page"
    with open(os.path.join(base_dir, "index.html"), 'w', encoding='utf-8') as f:
        f.write(page)
    print("Wrote index.html")
    print("Moves: " + ", ".join(MOVES[c][0] for c in CATEGORY_ORDER))
    print("Skill groups: " + ", ".join(name for name, _ in SKILL_GROUPS))


if __name__ == "__main__":
    build_site()
