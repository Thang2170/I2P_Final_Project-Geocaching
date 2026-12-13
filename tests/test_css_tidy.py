"""B: no dead CSS. A declaration is dead when a later rule with the same selector (in the
same @media, or in none) sets the same property in a file that always loads after it.
Dead rules made style fixes "not work": you changed one copy while a later copy won.

Load order (templates/_head.html, index.html): pixel, sprites, app, [styles: home page only], design.
If this test fails, delete the earlier copy it names (the later one is the one you see)."""
import re
import unittest

from tests import PROJECT_ROOT

ORDER = ["pixel", "sprites", "app", "styles", "design"]
ALWAYS = {"pixel", "sprites", "app", "design"}   # loaded on every page; styles.css only on the home page


def parse(name):
    """[(context, selectors, [(property, important)])] for one CSS file, in order."""
    with open(f"{PROJECT_ROOT}/static/css/{name}.css", encoding="utf-8") as f:
        text = re.sub(r"/\*.*?\*/", " ", f.read(), flags=re.S)
    rules = []

    def walk(i, context):
        while i < len(text):
            opening, closing = text.find("{", i), text.find("}", i)
            if closing != -1 and (opening == -1 or closing < opening):
                return closing + 1
            if opening == -1:
                return len(text)
            head = text[i:opening].strip()
            if head.startswith("@"):
                if re.match(r"@(media|supports)", head):
                    i = walk(opening + 1, context + (" ".join(head.split()),))
                else:                      # @keyframes, @font-face: not selectors, skip the block
                    depth, p = 1, opening + 1
                    while depth:
                        depth += {"{": 1, "}": -1}.get(text[p], 0)
                        p += 1
                    i = p
                continue
            end = text.find("}", opening)
            declarations = []
            for part in text[opening + 1:end].split(";"):
                if ":" in part:
                    prop, value = part.split(":", 1)
                    declarations.append((prop.strip().lower(), "!important" in value))
            rules.append((context, [" ".join(s.split()) for s in head.split(",")], declarations, name))
            i = end + 1
        return i

    walk(0, ())
    return rules


def dead_declarations():
    rules = [rule for name in ORDER for rule in parse(name)]
    found = []
    for index, (context, selectors, declarations, name) in enumerate(rules):
        allowed = set(ORDER) if name == "styles" else ALWAYS
        later = [r for r in rules[index + 1:] if r[3] in allowed and r[0] in (context, ())]
        for prop, important in declarations:
            if prop.startswith("--"):      # custom properties can be read elsewhere
                continue
            if all(any(sel in r[1] and any(p == prop and (imp or not important) for p, imp in r[2])
                       for r in later) for sel in selectors):
                found.append(f"{name}.css: {', '.join(selectors)} {{ {prop} }}")
    return found


class NoDeadCssTest(unittest.TestCase):
    def test_no_declaration_is_always_overridden(self):
        self.assertEqual(dead_declarations(), [])

    def test_the_check_finds_a_dead_copy(self):
        # the checker itself works: two rules for the same thing, the first can never win
        global parse
        real = parse
        try:
            parse = lambda name: ([((), [".a"], [("color", False)], name)] if name == "app" else
                                  [((), [".a"], [("color", False)], name)] if name == "design" else [])
            self.assertEqual(dead_declarations(), ["app.css: .a { color }"])
        finally:
            parse = real


if __name__ == "__main__":
    unittest.main()
