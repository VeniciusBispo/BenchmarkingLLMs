import re
from jinja2 import Environment, FileSystemLoader

from src.logger import logger


def latex_escape(text: str) -> str:
    if not isinstance(text, str):
        return str(text)

    conv = {
        "&": r"\&",
        "%": r"\%",
        "$": r"\$",
        "#": r"\#",
        "_": r"\_",
        "{": r"\{",
        "}": r"\}",
        "~": r"\textasciitilde{}",
        "^": r"\textasciicircum{}",
        "\\": r"\textbackslash{}",
    }

    regex = re.compile(
        "|".join(re.escape(str(key)) for key in sorted(conv.keys(), key=lambda item: -len(item)))
    )
    return regex.sub(lambda match: conv[match.group()], text)


class LatexRenderer:
    def __init__(self, template_dir: str = "templates"):
        self.template_dir = template_dir
        self.log = logger.getChild("LatexRenderer")
        self.env = Environment(
            loader=FileSystemLoader(self.template_dir),
            block_start_string="\\BLOCK{",
            block_end_string="}",
            variable_start_string="\\VAR{",
            variable_end_string="}",
            comment_start_string="\\#{",
            comment_end_string="}",
            line_statement_prefix="%%",
            line_comment_prefix="%#",
            trim_blocks=True,
            autoescape=False,
        )
        self.env.filters["latex_escape"] = latex_escape

    def render(self, template_name: str, context: dict) -> str:
        template = self.env.get_template(template_name)
        return template.render(context)


renderer = LatexRenderer()
