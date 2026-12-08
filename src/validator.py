import subprocess
import os
import tempfile
from typing import Optional
import mlflow
from pylatexenc.latexwalker import LatexWalker, LatexWalkerError

from src.logger import logger


class LatexValidator:
    def __init__(self, output_dir: str = "validation_logs"):
        self.output_dir = output_dir
        self.log = logger.getChild("LatexValidator")
        os.makedirs(self.output_dir, exist_ok=True)
        self.log.info(f"LatexValidator initialized with output_dir={output_dir}")

    def validate_syntax(self, tex_content: str) -> bool:
        try:
            walker = LatexWalker(tex_content)
            walker.get_latex_nodes()
            self.log.debug("LaTeX syntax validation passed")
            return True
        except LatexWalkerError as e:
            self.log.warning(f"LaTeX syntax error: {e}")
            return False

    def check_integrity(self, tex_content: str, run_id: Optional[str] = None) -> dict:
        self.log.info("Checking LaTeX integrity", extra={"run_id": run_id})

        if not self.validate_syntax(tex_content):
            result = {"status": "Syntax Error", "details": "Failed early parsing with pylatexenc"}
            if run_id:
                mlflow.log_param("validation_status", "syntax_error")
            self.log.warning("LaTeX validation failed - syntax error")
            return result

        with tempfile.TemporaryDirectory() as tmp_dir:
            tex_file_path = os.path.join(tmp_dir, "document.tex")
            with open(tex_file_path, "w", encoding="utf-8") as f:
                f.write(tex_content)

            try:
                process = subprocess.run(
                    ["pdflatex", "-interaction=nonstopmode", "-halt-on-error", "document.tex"],
                    cwd=tmp_dir,
                    capture_output=True,
                    text=True,
                    timeout=30,
                )

                if process.returncode == 0:
                    if run_id:
                        mlflow.log_param("validation_status", "Success")
                    self.log.info("LaTeX compiled successfully")
                    return {"status": "Success", "details": "PDF compiled successfully"}
                else:
                    log_file_path = os.path.join(tmp_dir, "document.log")
                    error_log = ""
                    if os.path.exists(log_file_path):
                        with open(log_file_path, "r", encoding="latin-1") as log_f:
                            lines = log_f.readlines()
                            error_log = "".join(lines[-5:])

                    if run_id:
                        mlflow.log_param("validation_status", "Compilation Failed")
                        artifact_path = os.path.join(self.output_dir, f"error_{run_id}.log")
                        with open(artifact_path, "w", encoding="utf-8") as art_f:
                            art_f.write(
                                f"STDOUT:\n{process.stdout}\n\n"
                                f"STDERR:\n{process.stderr}\n\n"
                                f"LOG EXTRACT:\n{error_log}"
                            )
                        mlflow.log_artifact(artifact_path)

                    self.log.warning("LaTeX compilation failed")
                    return {
                        "status": "Compilation Failed",
                        "returncode": process.returncode,
                        "error_summary": error_log,
                    }

            except subprocess.TimeoutExpired:
                self.log.error("LaTeX process timed out")
                return {"status": "Timeout", "details": "pdflatex process timed out"}
            except Exception as e:
                self.log.error(f"LaTeX validation error: {e}", exc_info=True)
                return {"status": "Error", "details": str(e)}


validator = LatexValidator()
