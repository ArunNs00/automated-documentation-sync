# Application Documentation

Documentation for the Automated Documentation Sync Streamlit application.

## Automated Source Changes

- Source file: `app.py`
- The following code differences were detected:

### Code Changes

```diff
diff --git a/app.py b/app.py
index 02b5c16..4ce627f 100644
--- a/app.py
+++ b/app.py
@@ -50,6 +50,7 @@ st.write(
 # ============================================================

 for key, default in {
+    "active_project_directory": None,
     "changed_files": [],
     "mapping_results": [],
     "proposals": [],
@@ -72,6 +73,29 @@ project_directory = st.text_input(
     placeholder="C:/Users/YourName/my-project",
 )

+# Clear previous project workflow data when directory changes.
+
+current_project_directory = (
+    str(Path(project_directory).expanduser().resolve())
+    if project_directory.strip()
+    else None
+)
+
+if (
+    st.session_state.active_project_directory
+    != current_project_directory
+):
+
+    st.session_state.active_project_directory = (
+        current_project_directory
+    )
+
+    st.session_state.changed_files = []
+    st.session_state.mapping_results = []
+    st.session_state.proposals = []
+    st.session_state.validation_errors = {}
+    st.session_state.application_results = None
+

 # ============================================================
 # MODULE 1: GIT CHANGE DETECTION
@@ -572,6 +596,25 @@ if st.session_state.proposals:
                     "This proposal has been rejected."
                 )

+            elif status == "SUCCEEDED":
+
+                st.success(
+                    "This proposal was successfully applied."
+                )
+
+            elif status == "FAILED":
+
+                st.error(
+                    "Application of this proposal failed."
+                )
+
+            elif status == "CANCELED":
+
+                st.warning(
+                    "Application was canceled because an earlier "
+                    "proposal could not be applied."
+                )
+
             else:

                 st.info(
@@ -629,10 +672,60 @@ if approved_proposals:

                 st.session_state.application_results = results

-                st.success(
-                    "Application process completed."
+                # Update proposal statuses using application results.
+
+                result_by_id = {
+                    result["proposal_id"]: result
+                    for result in results
+                    if isinstance(result, dict)
+                    and result.get("proposal_id")
+                }
+
+                for proposal in st.session_state.proposals:
+
+                    proposal_id = proposal.get("proposal_id")
+
+                    if proposal_id in result_by_id:
+
+                        application_result = result_by_id[
+                            proposal_id
+                        ]
+
+                        proposal["status"] = (
+                            application_result["status"]
+                        )
+
+                succeeded = sum(
+                    1 for result in results
+                    if result.get("status") == "SUCCEEDED"
+                )
+
+                failed = sum(
+                    1 for result in results
+                    if result.get("status") == "FAILED"
                 )

+                canceled = sum(
+                    1 for result in results
+                    if result.get("status") == "CANCELED"
+                )
+
+                if failed or canceled:
+
+                    st.warning(
+                        f"Application finished with issues. "
+                        f"Successful: {succeeded}, "
+                        f"Failed: {failed}, "
+                        f"Canceled: {canceled}."
+                    )
+
+                else:
+
+                    st.success(
+                        f"Successfully applied {succeeded} "
+                        "documentation proposal(s)."
+                    )
+
                 st.rerun()

             except FileOperationError as error:
```

- Source content SHA-256: `800c3a6aa44d9e52c55ef5babaf535adc0fe32706bd21b3f3312ffa15a280189`
