from setuptools import setup, find_packages

setup(
    name="agent-hardener",
    version="1.0.0",
    description="Framework-agnostic, zero-dependency Python utility suite for hardening AI agents.",
    long_description=open("README.md", encoding="utf-8").read(),
    long_description_content_type="text/markdown",
    author="AgentHardener Contributors",
    url="https://github.com/Perfex-3437/AgentHardener",
    py_modules=["agent_hardener"],
    classifiers=[
        "Development Status :: 4 - Beta",
        "Intended Audience :: Developers",
        "License :: OSI Approved :: MIT License",
        "Programming Language :: Python :: 3",
        "Programming Language :: Python :: 3.8",
        "Programming Language :: Python :: 3.9",
        "Programming Language :: Python :: 3.10",
        "Programming Language :: Python :: 3.11",
        "Programming Language :: Python :: 3.12",
        "Topic :: Software Development :: Libraries :: Application Frameworks",
        "Topic :: Security",
    ],
    python_requires=">=3.8",
)
