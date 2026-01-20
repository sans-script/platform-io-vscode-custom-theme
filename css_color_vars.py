#!/usr/bin/env python3
# css_color_vars.py
# Usage: python css_color_vars.py <arquivo.css> [start_index]

import re
import sys
from pathlib import Path

# Match hex colors, rgb/rgba, hsl/hsla and "transparent"
COLOR_PAT = re.compile(r'(?:#[0-9a-fA-F]{3,8}\b|rgba?\([^)]*\)|hsla?\([^)]*\)|\btransparent\b)', re.IGNORECASE)
# Match properties color, background, background-color (simple CSS parsing)
PROP_PAT = re.compile(r'(?P<prop>\b(?:color|background(?:-color)?)\b)\s*:\s*(?P<value>[^;]+);', re.IGNORECASE)


def normalize(tok):
    return tok.strip().lower()


def process_text(text, start_index=0):
    # Remove existing :root block (if any) to avoid altering it while scanning
    root_match = re.search(r":root\s*\{", text)
    existing_root = None
    start_idx = end_idx = None
    if root_match:
        start_idx = root_match.start()
        brace_idx = text.find('{', root_match.start())
        i = brace_idx + 1
        depth = 1
        while i < len(text) and depth > 0:
            if text[i] == '{':
                depth += 1
            elif text[i] == '}':
                depth -= 1
            i += 1
        end_idx = i
        existing_root = text[start_idx:end_idx]
        text_wo_root = text[:start_idx] + text[end_idx:]
    else:
        text_wo_root = text

    # split keeping comments so we don't change inside comments
    parts = re.split(r'(/\*.*?\*/)', text_wo_root, flags=re.S)
    mapping = {}       # normalized token -> var name
    orig_val = {}      # normalized token -> original first-seen token
    order = []

    # scan for all colors in non-comment parts (this picks rgba too, anywhere)
    for i, part in enumerate(parts):
        if i % 2 == 1:  # skip comment parts
            continue
        for c in COLOR_PAT.findall(part):
            k = normalize(c)
            if k not in mapping:
                mapping[k] = f'--color{start_index + len(mapping)}'
                orig_val[k] = c
                order.append(k)

    if not mapping:
        # no colors found (outside comments/root)
        return text, {}

    # replace color tokens in non-comment parts
    def repl_color(cm):
        c = cm.group(0)
        k = normalize(c)
        return f'var({mapping[k]})' if k in mapping else c

    for i, part in enumerate(parts):
        if i % 2 == 1:
            continue
        parts[i] = COLOR_PAT.sub(repl_color, part)

    new_text_wo_root = ''.join(parts)

    # prepare variable lines in order
    vars_lines = [f'  {mapping[k]}: {orig_val[k]};' for k in order]

    if existing_root:
        # insert vars into the existing root block after its opening brace
        insert_idx = existing_root.find('{') + 1
        new_root = existing_root[:insert_idx] + '\n' + '\n'.join(vars_lines) + existing_root[insert_idx:]
        # reassemble text: use new_text_wo_root (which has replacements) and insert new_root at original start
        before = new_text_wo_root[:start_idx]
        after = new_text_wo_root[start_idx:]
        new_text = before + new_root + after
    else:
        new_root_block = ":root {\n" + "\n".join(vars_lines) + "\n}\n\n"
        new_text = new_root_block + new_text_wo_root

    return new_text, {orig_val[k]: mapping[k] for k in order}


def main():
    if len(sys.argv) < 2:
        print("Uso: python css_color_vars.py <arquivo.css> [start_index]")
        sys.exit(1)
    p = Path(sys.argv[1])
    if not p.exists():
        print("Arquivo não encontrado:", p)
        sys.exit(1)
    start = int(sys.argv[2]) if len(sys.argv) > 2 else 45
    text = p.read_text(encoding='utf-8')
    new_text, mapping = process_text(text, start)
    if not mapping:
        print("Nenhuma cor de fonte/fundo encontrada para substituir.")
        return
    bak = p.with_suffix(p.suffix + '.bak')
    bak.write_text(text, encoding='utf-8')
    p.write_text(new_text, encoding='utf-8')
    print(f"Feito: {p}\nBackup: {bak}\nVariáveis adicionadas: {len(mapping)}")


if __name__ == "__main__":
    main()
