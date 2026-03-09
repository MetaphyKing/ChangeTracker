from setuptools import setup

setup(
    name="changetracker",
    version="1.0.0",
    description="File System Change Monitor & Audit Trail",
    long_description=open("README.md", encoding="utf-8").read(),
    long_description_content_type="text/markdown",
    author="ATLAS (Team Brain)",
    author_email="teambrain@metaphy.com",
    url="https://github.com/DonkRonk17/ChangeTracker",
    py_modules=["changetracker"],
    python_requires=">=3.8",
    install_requires=[],  # Zero external dependencies
    entry_points={
        "console_scripts": [
            "changetracker=changetracker:main",
        ],
    },
    classifiers=[
        "Development Status :: 5 - Production/Stable",
        "Intended Audience :: Developers",
        "License :: OSI Approved :: MIT License",
        "Programming Language :: Python :: 3",
        "Programming Language :: Python :: 3.8",
        "Programming Language :: Python :: 3.9",
        "Programming Language :: Python :: 3.10",
        "Programming Language :: Python :: 3.11",
        "Programming Language :: Python :: 3.12",
        "Operating System :: OS Independent",
        "Topic :: Software Development :: Libraries :: Python Modules",
        "Topic :: System :: Monitoring",
        "Topic :: Utilities",
    ],
    keywords="file-monitor change-tracking diff audit-trail sqlite",
)
