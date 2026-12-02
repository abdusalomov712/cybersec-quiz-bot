from dataclasses import dataclass, field


def go(name, **data):
    return dict(name=name, **data)


def button(label, name, **data):
    return (label, go(name, **data))


def back(action):
    return [("⬅️ Orqaga", action)]


@dataclass
class View:
    blocks: list
    rows: list = field(default_factory=list)
    file: str = ""


def view(text, rows=()):
    return View([text], list(rows))


def page_rows(action, page, pages):
    nav = []
    if page:
        nav.append(("⬅️ Oldingi", dict(action, page=page - 1)))
    if page + 1 < pages:
        nav.append(("Keyingi ➡️", dict(action, page=page + 1)))
    return [nav] if nav else []


def chunks(blocks, limit=4050):
    out = []
    for block in blocks:
        if len(block.encode("utf-16-le")) // 2 > limit:
            # Only unstructured admin diagnostics can exceed one message.
            for line in block.splitlines():
                out.extend(
                    chunks(
                        [line[i : i + 1900] for i in range(0, len(line), 1900)], limit
                    )
                )
        elif out and len((out[-1] + "\n\n" + block).encode("utf-16-le")) // 2 <= limit:
            out[-1] += "\n\n" + block
        else:
            out.append(block)
    return out
