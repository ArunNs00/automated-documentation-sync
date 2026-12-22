
import json
from pathlib import Path

import streamlit as st

from src.change_detector import (
    detect_changes,
    get_file_diff,
    GitCommandError,
)
from src.documentation_mapper import (
    map_changed_files,
    MappingConfigurationError,
)
from src.suggestion_generator import generate_suggestions
from src.approval_service import (
    validate_proposal,
    approve_proposal,
    reject_proposal,
    ApprovalError,
    AuditError,
)
from src.file_operations import (
    apply_approved_proposals,
    FileOperationError,
)


# ============================================================
# APPLICATION CONFIGURATION
# ============================================================

st.set_page_config(
    page_title="Automated Documentation Sync",
    page_icon="📘",
    layout="wide",
)

st.title("📘 Automated Documentation Sync")

st.write(
    "Detect source-code changes, generate documentation updates, "
    "and apply them safely with human approval."
)


# ============================================================
# SESSION STATE
# ============================================================

for key, default in {
    "active_project_directory": None,
    "changed_files": [],
    "mapping_results": [],
    "proposals": [],
    "validation_errors": {},
    "application_results": None,
}.items():

    if key not in st.session_state:
        st.session_state[key] = default


# ============================================================
# PROJECT CONFIGURATION
# ============================================================

st.subheader("Project Configuration")

project_directory = st.text_input(
    "Enter your project directory",
    placeholder="C:/Users/YourName/my-project",
)

# Clear previous project workflow data when directory changes.

current_project_directory = (
    str(Path(project_directory).expanduser().resolve())
    if project_directory.strip()
    else None
)

if (
    st.session_state.active_project_directory
    != current_project_directory
):

    st.session_state.active_project_directory = (
        current_project_directory
    )

    st.session_state.changed_files = []
    st.session_state.mapping_results = []
    st.session_state.proposals = []
    st.session_state.validation_errors = {}
    st.session_state.application_results = None


# ============================================================
# MODULE 1: GIT CHANGE DETECTION
# ============================================================

st.subheader("1. Git Change Detection")

if st.button("Detect Changes", type="primary"):

    if not project_directory.strip():

        st.warning("Please enter a project directory.")

    elif not Path(project_directory).is_dir():

        st.error("The project directory does not exist.")

    else:

        try:

            with st.spinner("Scanning project..."):

                changes = detect_changes(project_directory)

            st.session_state.changed_files = changes
            st.session_state.mapping_results = []
            st.session_state.proposals = []
            st.session_state.validation_errors = {}
            st.session_state.application_results = None

            if changes:

                st.success(
                    f"Found {len(changes)} changed file(s)."
                )

                st.dataframe(
                    changes,
                    use_container_width=True,
                )

            else:

                st.info("No supported source-code changes detected.")

        except GitCommandError as error:

            st.error(f"Git detection failed: {error}")


# DISPLAY ACTUAL CODE CHANGES

if st.session_state.changed_files:

    st.markdown("### Actual Source Code Changes")

    st.caption(
        "Expand a changed file to view its added and removed lines."
    )

    for change in st.session_state.changed_files:

        file_path = change["file_path"]

        with st.expander(
            f"📄 {file_path} — {change['change_type']}"
        ):

            st.write(f"**File:** {file_path}")

            st.write(
                f"**Staged:** {change['staged']}"
            )

            st.write(
                f"**Unstaged:** {change['unstaged']}"
            )

            try:

                diff = get_file_diff(
                    project_directory,
                    file_path,
                )

                if diff.strip():

                    st.markdown("**Code Difference**")

                    st.code(
                        diff,
                        language="diff",
                    )

                else:

                    st.info(
                        "No content differences are available for this file."
                    )

            except GitCommandError as error:

                st.error(
                    f"Could not display code changes: {error}"
                )


# ============================================================
# MODULE 2: DOCUMENTATION MAPPING
# ============================================================

st.subheader("2. Documentation Mapping")

mapping_json = st.text_area(
    "Configure source-to-documentation mappings (JSON)",
    value='{\n'
          '  "app.py": "docs/app.md",\n'
          '  "src/change_detector.py": "docs/change_detector.md",\n'
          '  "src/documentation_mapper.py": "docs/documentation_mapper.md",\n'
          '  "src/suggestion_generator.py": "docs/suggestion_generator.md",\n'
          '  "src/content_validator.py": "docs/content_validator.md",\n'
          '  "src/approval_service.py": "docs/approval_service.md",\n'
          '  "src/file_operations.py": "docs/file_operations.md"\n'
          '}',
    height=250,
)


if st.button("Map Documentation"):

    if not project_directory.strip():

        st.warning("Please enter a project directory.")

    elif not st.session_state.changed_files:

        st.warning("Detect changes first.")

    else:

        try:

            mapping_config = json.loads(mapping_json)

            if not isinstance(mapping_config, dict):

                st.error(
                    "Mapping configuration must be a JSON object."
                )

            else:

                results = map_changed_files(
                    project_directory,
                    st.session_state.changed_files,
                    mapping_config,
                )

                st.session_state.mapping_results = results
                st.session_state.proposals = []
                st.session_state.validation_errors = {}
                st.session_state.application_results = None

        except json.JSONDecodeError as error:

            st.error(
                f"Invalid JSON configuration: {error}"
            )

        except MappingConfigurationError as error:

            st.error(
                f"Invalid mapping configuration: {error}"
            )


if st.session_state.mapping_results:

    st.success("Documentation mapping completed.")

    st.dataframe(
        st.session_state.mapping_results,
        use_container_width=True,
    )


# ============================================================
# MODULE 3: DOCUMENTATION SUGGESTION GENERATION
# ============================================================

st.subheader("3. Documentation Suggestions")

if st.button("Generate Suggestions"):

    if not project_directory.strip():

        st.warning("Please enter a project directory.")

    elif not st.session_state.mapping_results:

        st.warning("Complete documentation mapping first.")

    else:

        try:

            with st.spinner("Generating suggestions..."):

                proposals = generate_suggestions(
                    project_directory,
                    st.session_state.mapping_results,
                )

            st.session_state.proposals = proposals
            st.session_state.validation_errors = {}
            st.session_state.application_results = None

            st.success(
                f"Generated {len(proposals)} proposal(s)."
            )

        except Exception as error:

            st.error(
                f"Suggestion generation failed: {error}"
            )


# ============================================================
# MODULE 4: CONTENT VALIDATION AND DOWNLOADS
# ============================================================

st.subheader("4. Content Validation and Proposal Downloads")

if st.session_state.proposals:

    if st.button("Validate Proposals", type="primary"):

        validation_errors = {}

        for index, proposal in enumerate(
            st.session_state.proposals
        ):

            if proposal.get("status") != "PENDING":
                continue

            try:

                validated = validate_proposal(proposal)

                st.session_state.proposals[index] = validated

            except ApprovalError as error:

                validation_errors[index] = str(error)

        st.session_state.validation_errors = validation_errors

    for index, proposal in enumerate(
        st.session_state.proposals
    ):

        documentation_path = proposal["documentation_path"]

        documentation_name = Path(
            documentation_path
        ).name

        original_content = proposal.get(
            "original_content",
            "",
        )

        proposed_content = proposal.get(
            "proposed_content",
            "",
        )

        with st.expander(
            f"Proposal {index + 1}: {documentation_path}"
        ):

            st.write(
                f"Status: **{proposal['status']}**"
            )

            if proposal["status"] == "VALIDATED":

                st.success("Content validation passed.")

            elif index in st.session_state.validation_errors:

                st.error(
                    "Content validation failed: "
                    + st.session_state.validation_errors[index]
                )

            elif proposal["status"] == "PENDING":

                st.info("Waiting for content validation.")

            # ORIGINAL DOCUMENTATION

            st.markdown("### Original Documentation")

            st.code(
                original_content,
                language="markdown",
            )

            # PROPOSED DOCUMENTATION

            st.markdown("### Proposed Documentation")

            st.code(
                proposed_content,
                language="markdown",
            )

            # DOWNLOAD OPTIONS

            st.markdown("### Download Documentation")

            col1, col2 = st.columns(2)

            with col1:

                st.download_button(
                    label="Download Original Documentation",
                    data=original_content,
                    file_name=f"{documentation_name}.original.md",
                    mime="text/markdown",
                    key=f"download_original_{index}",
                )

            with col2:

                st.download_button(
                    label="Download Proposed Documentation",
                    data=proposed_content,
                    file_name=f"{documentation_name}.proposed.md",
                    mime="text/markdown",
                    key=f"download_proposed_{index}",
                )

else:

    st.info(
        "Generate suggestions before validating proposals."
    )


# ============================================================
# MODULE 5: HUMAN APPROVAL
# ============================================================

st.subheader("5. Human Approval")

if st.session_state.proposals:

    reviewer = st.text_input(
        "Reviewer name",
        placeholder="Enter reviewer name",
    )

    for index, proposal in enumerate(
        st.session_state.proposals
    ):

        with st.expander(
            f"Approval: {proposal['documentation_path']}"
        ):

            status = proposal.get("status")

            st.write(
                f"Current status: **{status}**"
            )

            if status == "VALIDATED":

                reason = st.text_area(
                    "Approval / rejection reason",
                    key=f"decision_reason_{index}",
                    placeholder="Enter your review comments",
                )

                col1, col2 = st.columns(2)

                with col1:

                    if st.button(
                        "Approve Proposal",
                        key=f"approve_{index}",
                        type="primary",
                    ):

                        if not reviewer.strip():

                            st.warning(
                                "Please enter reviewer name."
                            )

                        elif not project_directory.strip():

                            st.warning(
                                "Please enter project directory."
                            )

                        else:

                            try:

                                approved = approve_proposal(
                                    proposal,
                                    reviewer,
                                    project_directory,
                                    reason=reason,
                                )

                                st.session_state.proposals[index] = (
                                    approved
                                )

                                st.success(
                                    "Proposal approved successfully."
                                )

                                st.rerun()

                            except (
                                ApprovalError,
                                AuditError,
                            ) as error:

                                st.error(
                                    f"Approval failed: {error}"
                                )

                with col2:

                    if st.button(
                        "Reject Proposal",
                        key=f"reject_{index}",
                    ):

                        if not reviewer.strip():

                            st.warning(
                                "Please enter reviewer name."
                            )

                        elif not reason.strip():

                            st.warning(
                                "Please provide a rejection reason."
                            )

                        else:

                            try:

                                rejected = reject_proposal(
                                    proposal,
                                    reviewer,
                                    reason,
                                    project_directory,
                                )

                                st.session_state.proposals[index] = (
                                    rejected
                                )

                                st.warning("Proposal rejected.")

                                st.rerun()

                            except (
                                ApprovalError,
                                AuditError,
                            ) as error:

                                st.error(
                                    f"Rejection failed: {error}"
                                )

            elif status == "APPROVED":

                st.success(
                    "This proposal has been approved."
                )

            elif status == "REJECTED":

                st.error(
                    "This proposal has been rejected."
                )

            elif status == "SUCCEEDED":

                st.success(
                    "This proposal was successfully applied."
                )

            elif status == "FAILED":

                st.error(
                    "Application of this proposal failed."
                )

            elif status == "CANCELED":

                st.warning(
                    "Application was canceled because an earlier "
                    "proposal could not be applied."
                )

            else:

                st.info(
                    "Validate this proposal before making a decision."
                )


# ============================================================
# MODULE 6: APPLY APPROVED DOCUMENTATION
# ============================================================

st.subheader("6. Apply Approved Documentation")

approved_proposals = [
    proposal
    for proposal in st.session_state.proposals
    if proposal.get("status") == "APPROVED"
]

if approved_proposals:

    st.write(
        f"Ready to apply: {len(approved_proposals)} "
        "approved proposal(s)."
    )

    if st.button(
        "Apply Approved Proposals",
        type="primary",
        key="apply_approved_proposals",
    ):

        if not project_directory.strip():

            st.warning("Please enter project directory.")

        elif not Path(project_directory).is_dir():

            st.error(
                "The project directory does not exist."
            )

        else:

            try:

                with st.spinner(
                    "Applying approved documentation..."
                ):

                    results = apply_approved_proposals(
                        project_directory,
                        approved_proposals,
                    )

                st.session_state.application_results = results

                # Update proposal statuses using application results.

                result_by_id = {
                    result["proposal_id"]: result
                    for result in results
                    if isinstance(result, dict)
                    and result.get("proposal_id")
                }

                for proposal in st.session_state.proposals:

                    proposal_id = proposal.get("proposal_id")

                    if proposal_id in result_by_id:

                        application_result = result_by_id[
                            proposal_id
                        ]

                        proposal["status"] = (
                            application_result["status"]
                        )

                succeeded = sum(
                    1 for result in results
                    if result.get("status") == "SUCCEEDED"
                )

                failed = sum(
                    1 for result in results
                    if result.get("status") == "FAILED"
                )

                canceled = sum(
                    1 for result in results
                    if result.get("status") == "CANCELED"
                )

                if failed or canceled:

                    st.warning(
                        f"Application finished with issues. "
                        f"Successful: {succeeded}, "
                        f"Failed: {failed}, "
                        f"Canceled: {canceled}."
                    )

                else:

                    st.success(
                        f"Successfully applied {succeeded} "
                        "documentation proposal(s)."
                    )

                st.rerun()

            except FileOperationError as error:

                st.error(
                    f"Application failed: {error}"
                )

            except Exception as error:

                st.error(
                    f"Unexpected application error: {error}"
                )

else:

    st.info(
        "No approved proposals are available to apply."
    )


# ============================================================
# APPLICATION RESULTS
# ============================================================

if st.session_state.application_results is not None:

    st.subheader("Application Results")

    st.write(
        st.session_state.application_results
    )
