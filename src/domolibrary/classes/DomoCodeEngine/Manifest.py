__all__ = ["CodeEngineManifest"]

import os
from dataclasses import dataclass
from typing import Any

from ...routes.codeengine.exceptions import CodeEngine_InvalidPackageError
from ...utils import (
    convert as dmcv,
)
from ...utils import (
    files as dmfi,
)
from .Manifest_Function import CodeEngineManifest_Function

# Domo caps a function's manifest `description` at exactly 1024 characters, and
# the description is derived from the function's docstring. At 1025 the package
# create/deploy fails with HTTP 400 and the body
#     {"message": "There was an issue in creating your package version"}
# which names no field, no function and no limit - so the only signal is that a
# package which differs from a working one only by prose suddenly stops
# deploying. Measured by binary search against a second test instance on 2026-08-29:
# 1024 creates, 1025 does not.
MAX_FUNCTION_DESCRIPTION_LEN = 1024


@dataclass
class CodeEngineManifest:
    functions: list[CodeEngineManifest_Function]
    configuration: dict[str, Any]

    raw: str = None

    def validate_descriptions(self) -> None:
        """Raise if any function docstring exceeds Domo's description cap.

        Called before the manifest is sent so an over-long docstring fails here,
        naming the function and the overage, instead of as Domo's anonymous 400.
        See MAX_FUNCTION_DESCRIPTION_LEN for how the limit was established.
        """
        too_long = [
            (fn.name, len(fn.description or ""))
            for fn in self.functions
            if len(fn.description or "") > MAX_FUNCTION_DESCRIPTION_LEN
        ]
        if not too_long:
            return

        detail = "; ".join(
            f"{name} is {size} chars ({size - MAX_FUNCTION_DESCRIPTION_LEN} over)"
            for name, size in too_long
        )
        raise CodeEngine_InvalidPackageError(
            message=(
                f"Function docstring exceeds Domo's {MAX_FUNCTION_DESCRIPTION_LEN}-character "
                f"description limit: {detail}. Domo rejects this with a 400 that names no "
                f"field. Move the extra prose into module-level comments, which are not capped."
            )
        )

    @classmethod
    def from_python_file(
        cls, file_path: str, accounts_mapping: list[Any]
    ) -> "CodeEngineManifest":
        """
        Analyze all functions in a Python script file and return a structured manifest.

        This is the main public method that orchestrates the complete analysis process.
        It loads the specified file, parses its AST, and generates comprehensive metadata
        descriptions for every function found in the script, returning them as a Manifest object.

        Args:
            file_path (str): Path to the Python script file to analyze

        Returns:
            Manifest: A manifest object containing:
                - functions (list[FunctionMetadata]): list of function metadata objects
                - configuration (dict[str, Any]): Configuration dictionary with accountsMapping

        Error Handling:
            - Returns a Manifest with empty functions list if file loading fails
            - Prints error messages for individual function analysis failures but continues processing
            - Skips functions that cannot be analyzed due to errors

        Example:
            >>> analyzer = CodeEngineScriptAnalyzer()
            >>> manifest = analyzer.analyze_all_functions('my_script.py')
            >>> for func in manifest.functions:
            ...     print(f"Function: {func.name} ({len(func.inputs)} parameters)")

        Note:
            This method walks the entire AST and processes all function definitions found,
            including nested functions and methods within classes.
        """
        content = dmcv.convert_python_to_ast_module(
            python_file_path=file_path, return_str=True
        )

        ast_module = dmcv.convert_python_to_ast_module(python_str=content)

        return cls(
            functions=[
                CodeEngineManifest_Function.from_ast_function_def(
                    ast_fn, original_module_string=content
                )
                for ast_fn in dmcv.extract_ast_functions(ast_module)
            ],
            configuration={"accountsMapping": accounts_mapping or []},
        )

    @classmethod
    def from_python_string(
        cls, python_str: str, accounts_mapping: list[Any], validate: bool = True
    ) -> "CodeEngineManifest":
        """
        Analyze all functions in a Python script string and return a structured manifest.

        This is the main public method that orchestrates the complete analysis process.
        It loads the specified string, parses its AST, and generates comprehensive metadata
        descriptions for every function found in the script, returning them as a Manifest object.

        Args:
            python_str (str): Python script content to analyze

        Returns:
            Manifest: A manifest object containing:
                - functions (list[FunctionMetadata]): list of function metadata objects
                - configuration (dict[str, Any]): Configuration dictionary with accountsMapping

        Error Handling:
            - Returns a Manifest with empty functions list if string loading fails
            - Prints error messages for individual function analysis failures but continues processing
            - Skips functions that cannot be analyzed due to errors

        Example:
            >>> analyzer = CodeEngineScriptAnalyzer()
            >>> manifest = analyzer.analyze_all_functions('def my_func(x): return x')
            >>> for func in manifest.functions:
            ...     print(f"Function: {func.name} ({len(func.inputs)} parameters)")

        Note:
            This method walks the entire AST and processes all function definitions found,
            including nested functions and methods within classes.
        """
        ast_module = dmcv.convert_python_to_ast_module(
            python_str=python_str, return_str=False
        )

        manifest = cls(
            functions=[
                CodeEngineManifest_Function.from_ast_function_def(
                    ast_fn, original_module_string=python_str
                )
                for ast_fn in dmcv.extract_ast_functions(ast_module)
            ],
            configuration={"accountsMapping": accounts_mapping or []},
        )
        # validate=False on the READ path: the description cap is a write-side
        # constraint, and refusing to parse a package that already exists in
        # Domo would break inspection of it for no benefit.
        if validate:
            manifest.validate_descriptions()
        return manifest

    @classmethod
    def from_api(cls, obj):
        cem = cls.from_python_string(
            python_str=obj.get("code"), accounts_mapping=[], validate=False
        )
        cem.raw = obj

        for cfn in cem.functions:
            cfn._target_from_api = next(
                (
                    fn_obj
                    for fn_obj in obj["functions"]
                    if fn_obj and fn_obj["name"] == cfn.name
                ),
                None,
            )

        return cem

    def to_dict(self) -> dict[str, Any]:
        """Convert manifest to dictionary format for API submission.

        Returns:
            Dictionary with 'functions' and 'configuration' keys.
        """
        return {
            "functions": [fn.to_dict() for fn in self.functions],
            "configuration": self.configuration,
        }

    def download_source_code(
        self, export_folder: str = "./EXPORT", replace_folder: bool = False
    ):
        dmfi.upsert_file(
            os.path.join(export_folder, "index.py"),
            content=self.raw.get("code"),
            replace_folder=replace_folder,
        )

        return [
            fn.download_source_code(export_folder=export_folder)
            for fn in self.functions
        ]
        # return file_name
