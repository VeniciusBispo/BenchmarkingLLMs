"""Setup do projeto LLM Benchmarking Pro"""

from setuptools import setup, find_packages

setup(
    name="benchmarking-llms",
    version="1.0.0",
    description="Sistema de Benchmarking para Extração de ATAs com LLMs",
    author="Seu Nome",
    author_email="seu.email@example.com",
    url="https://github.com/username/benchmarking-llms",
    packages=find_packages(),
    python_requires=">=3.9",
    install_requires=[
        "streamlit>=1.28.0",
        "litellm>=1.0.0",
        "mlflow>=2.0.0",
        "python-dotenv>=1.0.0",
        "docling>=1.0.0",
        "PyMuPDF>=1.23.0,<2.0",
        "Pillow>=9.0.0",
        "paddlepaddle>=2.6.2,<3.0",
        "paddleocr>=2.7.0,<3.0",
        "pytesseract>=0.3.10",
        "jinja2>=3.1.0",
        "pylatexenc>=2.9",
        "pandas>=2.0.0",
        "plotly>=5.0.0",
        "scikit-learn>=1.3.0",
        "python-Levenshtein>=0.21.0",
        "openpyxl>=3.1.0",
        "python-json-logger>=2.0.0",
    ],
    extras_require={
        "dev": [
            "pytest>=7.4.0",
            "pytest-cov>=4.1.0",
            "pytest-asyncio>=0.21.0",
            "black>=23.0.0",
            "flake8>=6.0.0",
            "mypy>=1.0.0",
            "pre-commit>=3.0.0",
            "bandit>=1.7.0",
        ],
    },
    classifiers=[
        "Development Status :: 4 - Beta",
        "Intended Audience :: Developers",
        "License :: OSI Approved :: MIT License",
        "Programming Language :: Python :: 3.9",
        "Programming Language :: Python :: 3.10",
        "Programming Language :: Python :: 3.11",
    ],
)
