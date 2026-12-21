## Automated Source Changes

- Source file: `src/suggestion_generator.py`
- The following code differences were detected:

### Code Changes

```diff
diff --git a/src/suggestion_generator.py b/src/suggestion_generator.py
index a6582a5..167b6ed 100644
--- a/src/suggestion_generator.py
+++ b/src/suggestion_generator.py
@@ -1,3 +1,4 @@
+
 """Create deterministic documentation proposals from source and Markdown files."""

 from __future__ import annotations
@@ -5,6 +6,7 @@ from __future__ import annotations
 import hashlib
 import os
 import stat
+import subprocess
 from pathlib import Path, PurePosixPath, PureWindowsPath
 from typing import Iterable, Mapping

@@ -16,11 +18,13 @@ class SuggestionGenerationError(RuntimeError):
 def _project_path(project_directory: str | os.PathLike[str]) -> Path:
     """Return a validated project directory."""
     project_path = Path(project_directory).resolve(strict=False)
+
     if not project_path.is_dir():
         raise SuggestionGenerationError(
             f"Project directory does not exist or is not a directory: "
             f"{project_path}"
         )
+
     return project_path


@@ -30,11 +34,13 @@ def _normalize_relative_path(value: object, description: str) -> str:
         raise SuggestionGenerationError(f"{description} must be a string")

     value = value.strip().replace("\\", "/")
+
     if not value:
         raise SuggestionGenerationError(f"{description} cannot be empty")

     posix_path = PurePosixPath(value)
     windows_path = PureWindowsPath(value)
+
     if (
         posix_path.is_absolute()
         or windows_path.is_absolute()
@@ -44,34 +50,41 @@ def _normalize_relative_path(value: object, description: str) -> str:
             f"{description} must be project-relative, not absolute or "
             f"drive-relative: {value}"
         )
+
     if ".." in posix_path.parts:
         raise SuggestionGenerationError(
             f"{description} cannot contain parent traversal: {value}"
         )

     normalized = posix_path.as_posix().strip("/")
+
     if not normalized:
         raise SuggestionGenerationError(f"{description} cannot be empty")
+
     return normalized


 def _safe_path(project_path: Path, relative_path: str) -> Path:
     """Reject symlinks and paths outside the project directory."""
     current = project_path
+
     for part in PurePosixPath(relative_path).parts:
         current = current / part
+
         if current.is_symlink():
             raise SuggestionGenerationError(
                 f"Symlinks are not allowed for path: {relative_path}"
             )

     resolved = (project_path / relative_path).resolve(strict=False)
+
     try:
         resolved.relative_to(project_path)
     except ValueError as error:
         raise SuggestionGenerationError(
             f"Path resolves outside the project directory: {relative_path}"
         ) from error
+
     return resolved


@@ -131,10 +144,92 @@ def _read_utf8_file(
             error.end,
             f"{description} file is not valid UTF-8: {relative_path}",
         ) from error
+
     return text, raw_content


-def _replace_source_section(original_content: str, source_block: str) -> str:
+def _get_source_diff(
+    project_path: Path,
+    source_path: str,
+) -> str:
+    """Retrieve tracked and untracked source-code differences from Git."""
+
+    try:
+        result = subprocess.run(
+            [
+                "git",
+                "diff",
+                "--no-ext-diff",
+                "--no-color",
+                "HEAD",
+                "--",
+                source_path,
+            ],
+            cwd=project_path,
+            capture_output=True,
+            text=True,
+            encoding="utf-8",
+            errors="replace",
+            check=False,
+        )
+
+        if result.returncode != 0:
+            return "Git diff could not be retrieved."
+
+        if result.stdout.strip():
+            return result.stdout.strip()
+
+        # Git diff does not display untracked file contents.
+        status_result = subprocess.run(
+            [
+                "git",
+                "status",
+                "--porcelain",
+                "--",
+                source_path,
+            ],
+            cwd=project_path,
+            capture_output=True,
+            text=True,
+            encoding="utf-8",
+            errors="replace",
+            check=False,
+        )
+
+        if status_result.returncode != 0:
+            return "Git status could not be retrieved."
+
+        if status_result.stdout.strip():
+            source_full_path = _safe_path(project_path, source_path)
+            source_content, _ = _read_utf8_file(
+                source_full_path,
+                source_path,
+                "Source",
+            )
+
+            diff_lines = [
+                f"--- /dev/null",
+                f"+++ b/{source_path}",
+                "@@ New file @@",
+            ]
+
+            diff_lines.extend(
+                f"+{line}"
+                for line in source_content.splitlines()
+            )
+
+            return "\n".join(diff_lines)
+
+        return "No source-code differences found."
+
+    except OSError:
+        return "Git diff could not be retrieved."
+
+
+def _replace_source_section(
+    original_content: str,
+    source_block: str,
+) -> str:
     """Preserve existing Markdown and replace or append a source block."""
     heading = "## Automated Source Changes"
     lines = original_content.splitlines(keepends=True)
@@ -143,10 +238,12 @@ def _replace_source_section(original_content: str, source_block: str) -> str:

     start = None
     end = len(lines)
+
     for index, line in enumerate(lines):
         if line.rstrip("\r\n") == heading:
             start = index
             continue
+
         if start is not None and line.startswith("## ") and index > start:
             end = index
             break
@@ -155,12 +252,13 @@ def _replace_source_section(original_content: str, source_block: str) -> str:
         if not original_content:
             return source_block

-        if original_content.endswith((newline + newline)):
+        if original_content.endswith(newline + newline):
             separator = ""
         elif original_content.endswith(newline):
             separator = newline
         else:
             separator = newline + newline
+
         return original_content + separator + source_block

     return "".join(lines[:start]) + source_block + "".join(lines[end:])
@@ -169,12 +267,18 @@ def _replace_source_section(original_content: str, source_block: str) -> str:
 def _build_source_block(
     source_path: str,
     source_content_hash: str,
+    source_diff: str,
 ) -> str:
-    """Build a deterministic Markdown section from source metadata."""
+    """Build a deterministic Markdown section with actual source changes."""
+
     return (
         "## Automated Source Changes\n\n"
         f"- Source file: `{source_path}`\n"
-        "- The source file changed and this documentation should be reviewed.\n"
+        "- The following code differences were detected:\n\n"
+        "### Code Changes\n\n"
+        "```diff\n"
+        f"{source_diff}\n"
+        "```\n\n"
         f"- Source content SHA-256: `{source_content_hash}`\n"
     )

@@ -207,6 +311,7 @@ def generate_suggestion(
     return status FAILED instead of modifying a documentation file.
     """
     project_path = _project_path(project_directory)
+
     source = _normalize_relative_path(source_path, "Source path")
     documentation = _normalize_relative_path(
         documentation_path,
@@ -220,35 +325,55 @@ def generate_suggestion(

     try:
         source_full_path = _safe_path(project_path, source)
+
         _source_content, source_raw = _read_utf8_file(
             source_full_path,
             source,
             "Source",
         )
-    except (FileNotFoundError, PermissionError, OSError, ValueError, UnicodeDecodeError) as error:
-        return _failed_proposal(
-            source,
-            documentation,
-            str(error),
-        )
+    except (
+        FileNotFoundError,
+        PermissionError,
+        OSError,
+        ValueError,
+        UnicodeDecodeError,
+    ) as error:
+        return _failed_proposal(source, documentation, str(error))

     try:
         documentation_full_path = _safe_path(project_path, documentation)
+
         original_content, original_raw = _read_utf8_file(
             documentation_full_path,
             documentation,
             "Documentation",
         )
-    except (FileNotFoundError, PermissionError, OSError, ValueError, UnicodeDecodeError) as error:
-        return _failed_proposal(
-            source,
-            documentation,
-            str(error),
-        )
+    except (
+        FileNotFoundError,
+        PermissionError,
+        OSError,
+        ValueError,
+        UnicodeDecodeError,
+    ) as error:
+        return _failed_proposal(source, documentation, str(error))

     source_hash = hashlib.sha256(source_raw).hexdigest()
-    source_block = _build_source_block(source, source_hash)
-    proposed_content = _replace_source_section(original_content, source_block)
+
+    # Retrieve actual source-code differences from Git.
+    source_diff = _get_source_diff(project_path, source)
+
+    # Generate documentation proposal containing actual code differences.
+    source_block = _build_source_block(
+        source,
+        source_hash,
+        source_diff,
+    )
+
+    proposed_content = _replace_source_section(
+        original_content,
+        source_block,
+    )
+
     original_hash = hashlib.sha256(original_raw).hexdigest()

     return {
@@ -283,6 +408,7 @@ def generate_suggestions(
             ) from error

     proposals: list[dict[str, object]] = []
+
     for mapping_result in results:
         if not isinstance(mapping_result, Mapping):
             raise SuggestionGenerationError(
@@ -299,6 +425,7 @@ def generate_suggestions(

         source_path = mapping_result.get("source_path")
         documentation_path = mapping_result.get("documentation_path")
+
         if not isinstance(source_path, str) or not isinstance(
             documentation_path,
             str,
```

- Source content SHA-256: `4a92fe5ffaee2d978f347533d36dcd270a880bfc4c9c9862000514592b8a9386`
