import streamlit as st
import requests
import pandas as pd
import os

# --------------------------------------------------
# FastAPI Backend URL
# --------------------------------------------------

try:
    API_URL = st.secrets["API_URL"]
except Exception:
    API_URL = "http://127.0.0.1:8000"

st.set_page_config(
    page_title="AI QA Platform",
    page_icon="🤖",
    layout="wide"
)


st.title("🤖 AI QA Platform")
st.caption(
    "Intelligent Software Testing — "
    "From Requirements to Automation"
)
# --------------------------------------------------
# Top Header / Analyze Button
# --------------------------------------------------

intro_col, analyze_col = st.columns([4, 1])

with intro_col:
    st.write(
        "Enter a requirement and generate detailed software test cases using AI."
    )

with analyze_col:
    analyze_button = st.button(
        "🔍 Analyze Requirement Quality",
        use_container_width=True
    )


# --------------------------------------------------
# Requirement input
# --------------------------------------------------

requirement = st.text_area(
    "📝 Requirement",
    placeholder=(
        "Example: User should be able to login "
        "using a valid username and password."
    ),
    height=120
)

# --------------------------------------------------
# Requirement Quality Analysis Popup
# --------------------------------------------------

@st.dialog("🔍 Requirement Quality Analysis")
def show_requirement_analysis(analysis):

    score_col, level_col, testability_col = st.columns(3)

    with score_col:
        st.metric(
            "Quality Score",
            f"{analysis.get('quality_score', 0)}/100"
        )

    with level_col:
        st.metric(
            "Quality Level",
            analysis.get(
                "quality_level",
                "Unknown"
            )
        )

    with testability_col:
        st.metric(
            "Testability",
            analysis.get(
                "testability",
                "Unknown"
            )
        )

    st.divider()

    st.markdown("### ✅ Strengths")

    for item in analysis.get("strengths", []):
        st.write(f"• {item}")


    st.markdown("### ❌ Issues")

    for item in analysis.get("issues", []):
        st.write(f"• {item}")


    st.markdown("### ⚠️ Missing Information")

    for item in analysis.get("missing_information", []):
        st.write(f"• {item}")


    st.markdown("### ⚠️ Ambiguities")

    for item in analysis.get("ambiguities", []):
        st.write(f"• {item}")


    st.markdown("### 💡 Recommended Improvements")

    for item in analysis.get(
        "recommended_improvements",
        []
    ):
        st.write(f"• {item}")


    st.markdown("### ❓ Questions for Product Owner")

    for item in analysis.get(
        "questions_for_product_owner",
        []
    ):
        st.write(f"• {item}")

# --------------------------------------------------
# Requirement Quality Analysis
# --------------------------------------------------

if analyze_button:

    if not requirement.strip():

        st.warning(
            "Please enter a requirement first."
        )

    else:

        try:

            with st.spinner(
                "🤖 Analyzing requirement quality..."
            ):

                response = requests.post(
                    f"{API_URL}/analyze-requirement",
                    json={
                        "requirement": requirement
                    }
                )

            if response.status_code == 200:

                result = response.json()

                analysis = result["analysis"]

                st.session_state["requirement_analysis"] = analysis

                show_requirement_analysis(analysis)

            else:

                st.error(
                    f"Backend error "
                    f"({response.status_code})"
                )

                st.code(response.text)

        except requests.exceptions.ConnectionError:

            st.error(
                "❌ Cannot connect to FastAPI backend. "
                "Make sure FastAPI is running."
            )


# --------------------------------------------------
# TEST COVERAGE ANALYSIS POPUP
# --------------------------------------------------

@st.dialog("📊 Requirement Coverage Analysis", width="large")
def show_coverage_analysis(coverage):

    score = coverage.get("overall_coverage_score", 0)
    level = coverage.get("coverage_level", "Unknown")

    summary = coverage.get("coverage_summary", {})

    covered = summary.get("covered", 0)
    partial = summary.get("partially_covered", 0)
    not_covered = summary.get("not_covered", 0)
    total = summary.get("total_requirements", 0)

    # Overall score
    st.subheader("Overall Coverage")

    score_col, level_col = st.columns(2)

    with score_col:
        st.metric("Coverage Score", f"{score}%")

    with level_col:
        st.metric("Coverage Level", level)

    st.progress(min(max(float(score) / 100, 0), 1))

    st.divider()

    # Coverage summary
    st.subheader("Coverage Summary")

    col1, col2, col3, col4 = st.columns(4)

    col1.metric("Total", total)
    col2.metric("Covered", covered)
    col3.metric("Partial", partial)
    col4.metric("Not Covered", not_covered)

    st.divider()

    # Requirement coverage details
    st.subheader("Requirement-by-Requirement Analysis")

    for item in coverage.get("requirement_coverage", []):

        requirement_item = item.get("requirement_item", "Requirement")
        status = item.get("coverage_status", "Unknown")

        with st.expander(f"{status} — {requirement_item}"):

            st.write("**Coverage Explanation**")
            st.write(item.get("coverage_explanation", "No explanation provided."))

            st.write("**Supporting Test Cases**")
            st.write(", ".join(item.get("supporting_test_case_ids", [])) or "None")

            missing = item.get("missing_scenarios", [])

            if missing:
                st.write("**Missing Scenarios**")
                for scenario in missing:
                    st.write(f"• {scenario}")

    st.divider()


    # Coverage gaps
    st.subheader("Coverage Gaps")

    coverage_gaps = coverage.get("coverage_gaps", [])

    for gap in coverage_gaps:
        st.warning(gap if isinstance(gap, str) else str(gap))

    # Generate missing test cases
    st.divider()
    st.subheader("🧪 Generate Missing Test Cases")

    if coverage_gaps:

        if st.button(
            "✨ Generate Missing Test Cases",
            use_container_width=True,
            key="generate_missing_cases_button"
        ):

            saved_requirement = st.session_state.get(
                "requirement", ""
            )

            existing_test_cases = st.session_state.get(
                "test_cases", []
            )

            if not saved_requirement.strip():
                st.error("Original requirement not found.")

            elif not existing_test_cases:
                st.error("Existing test cases not found.")

            else:
                try:
                    with st.spinner(
                        "🤖 Generating missing test cases..."
                    ):
                        response = requests.post(
                            f"{API_URL}/generate-missing-testcases",
                            json={
                                "requirement": saved_requirement,
                                "existing_test_cases": existing_test_cases,
                                "coverage_gaps": coverage_gaps
                            },
                            timeout=300
                        )

                    if response.status_code == 200:

                        result = response.json()

                        new_cases = result.get(
                            "missing_test_cases", []
                        )

                        # Prevent duplicate test case IDs
                        existing_ids = {
                            tc.get("test_case_id")
                            for tc in existing_test_cases
                        }

                        unique_new_cases = [
                            tc for tc in new_cases
                            if tc.get("test_case_id")
                            and tc.get("test_case_id") not in existing_ids
                        ]

                        # Merge new cases with existing cases
                        updated_test_cases = (
                            existing_test_cases + unique_new_cases
                        )

                        st.session_state["test_cases"] = (
                            updated_test_cases
                        )

                        st.session_state["missing_test_cases"] = (
                            unique_new_cases
                        )

                        st.success(
                            f"Successfully generated "
                            f"{len(unique_new_cases)} new test case(s)!"
                        )

                    else:
                        st.error("Missing test case generation failed.")
                        st.code(response.text)

                except requests.exceptions.ConnectionError:
                    st.error("Cannot connect to FastAPI backend.")

                except requests.exceptions.Timeout:
                    st.error("Generation timed out. Please try again.")

                except requests.exceptions.RequestException as e:
                    st.error(f"Request failed: {str(e)}")

    else:
        st.success("No coverage gaps identified.")

    # Display newly generated cases
    new_cases = st.session_state.get("missing_test_cases", [])

    if new_cases:
        st.divider()
        st.subheader("✅ Newly Generated Test Cases")

        for case in new_cases:
            with st.expander(
                f"{case.get('test_case_id', '')} — "
                f"{case.get('title', '')}"
            ):
                st.write(case.get("description", ""))

                for index, step in enumerate(
                    case.get("steps", []), start=1
                ):
                    st.write(f"**Step {index}:** {step.get('step', '')}")
                    st.write(
                        f"Test data: {step.get('test_data', '')}"
                    )
                    st.write(
                        f"Expected result: "
                        f"{step.get('expected_result', '')}"
                    )

                st.write(
                    f"**Priority:** {case.get('priority', '')}"
                )
                st.write(
                    f"**Severity:** {case.get('severity', '')}"
                )

    st.divider()


    # Additional analysis
    additional = coverage.get("additional_analysis", {})

    st.subheader("Additional QA Analysis")

    with st.expander("⚠️ Unsupported Assumptions"):
        assumptions = additional.get("unsupported_assumptions", [])

        if assumptions:
            for item in assumptions:
                st.write(f"**{item.get('test_case_id', '')}**")
                st.write(item.get("assumption", ""))
                st.write(item.get("reason", ""))
                st.info(item.get("recommendation", ""))
        else:
            st.success("No unsupported assumptions identified.")

    with st.expander("💡 Recommended Additional Scenarios"):
        scenarios = additional.get("recommended_additional_scenarios", [])

        if scenarios:
            for item in scenarios:
                st.write(f"**{item.get('scenario', '')}**")
                st.write(item.get("reason", ""))
        else:
            st.write("No additional scenarios recommended.")

    with st.expander("❓ Requirement Clarity Issues"):
        issues = additional.get("requirement_clarity_issues", [])

        if issues:
            for item in issues:
                st.write(f"**{item.get('requirement_item', '')}**")
                st.write(item.get("clarity_issue", ""))
                st.info(item.get("clarification_question", ""))
        else:
            st.success("No requirement clarity issues identified.")

    st.divider()

    # Strengths
    st.subheader("✅ Strengths")

    for item in coverage.get("strengths", []):
        st.write(f"• {item}")

    # Recommendations
    st.subheader("🚀 Recommendations")

    for item in coverage.get("recommendations", []):
        st.write(f"• {item}")


# --------------------------------------------------
# Top Action Buttons
# --------------------------------------------------

generate_col, export_col, coverage_col = st.columns([1, 1, 1])


# --------------------------------------------------
# Generate Test Cases
# --------------------------------------------------

with generate_col:

    if st.button(
        "🚀 Generate Test Cases",
        type="primary",
        use_container_width=True
    ):

        if not requirement.strip():

            st.warning(
                "Please enter a requirement."
            )

        else:

            try:

                with st.spinner(
                    "🤖 Generating test cases..."
                ):

                    response = requests.post(
                        f"{API_URL}/generate-testcases",
                        json={
                            "requirement": requirement
                        }
                    )


                if response.status_code == 200:

                    result = response.json()

                    # Store test cases
                    st.session_state["test_cases"] = (
                        result["test_cases"]
                    )

                    st.session_state["requirement"] = (
                        requirement
                    )

                    # Remove previously generated Excel
                    if "excel_file" in st.session_state:
                        del st.session_state["excel_file"]

                    st.success(
                        "✅ Test cases generated successfully!"
                    )

                else:

                    st.error(
                        f"Backend error "
                        f"({response.status_code})"
                    )

                    st.code(
                        response.text
                    )


            except requests.exceptions.ConnectionError:

                st.error(
                    "❌ Cannot connect to FastAPI backend. "
                    "Make sure FastAPI is running."
                )


# --------------------------------------------------
# Excel Export Button
# --------------------------------------------------

with export_col:

    if "test_cases" in st.session_state:

        if st.button(
            "📁 Create & Download Excel",
            use_container_width=True
        ):

            try:

                with st.spinner(
                    "Creating Excel file..."
                ):

                    excel_response = requests.post(
                         f"{API_URL}/generate-excel",
                        json={
                            "test_cases": (
                                st.session_state["test_cases"]
                            )
                        }
                    )


                if excel_response.status_code == 200:

                    # Save Excel in session
                    st.session_state[
                        "excel_file"
                    ] = excel_response.content

                    st.success(
                        "✅ Excel file created successfully!"
                    )


                else:

                    st.error(
                        "❌ Excel generation failed."
                    )

                    st.code(
                        excel_response.text
                    )


            except requests.exceptions.ConnectionError:

                st.error(
                    "❌ Cannot connect to FastAPI backend."
                )


        # ------------------------------------------
        # Download button
        # ------------------------------------------

        if "excel_file" in st.session_state:

            st.download_button(
                label="⬇️ Download Test Cases Excel",
                data=st.session_state["excel_file"],
                file_name="Generated_Test_Cases.xlsx",
                mime=(
                    "application/vnd.openxmlformats-"
                    "officedocument.spreadsheetml.sheet"
                ),
                use_container_width=True
            )


# --------------------------------------------------
# REQUIREMENT COVERAGE ANALYSIS Button
# --------------------------------------------------

with coverage_col:

    if "test_cases" in st.session_state:

        if st.button(
            "📊 Analyze Test Coverage",
            use_container_width=True
        ):

            saved_requirement = st.session_state.get(
                "requirement",
                ""
            )

            test_cases = st.session_state.get(
                "test_cases",
                []
            )

            if not saved_requirement.strip():

                st.warning(
                    "Please generate test cases first."
                )

            elif not test_cases:

                st.warning(
                    "No test cases available for coverage analysis."
                )

            else:

                try:

                    with st.spinner(
                        "🤖 Analyzing requirement coverage..."
                    ):

                        coverage_response = requests.post(
                            f"{API_URL}/analyze-coverage",
                            json={
                                "requirement": saved_requirement,
                                "test_cases": test_cases
                            },
                            timeout=300
                        )


                    if coverage_response.status_code == 200:

                        coverage_result = coverage_response.json()

                        coverage_data = coverage_result.get("coverage", {})

                        st.session_state["coverage_analysis"] = coverage_data

                        show_coverage_analysis(coverage_data)

                    else:

                        st.error(
                            "Coverage analysis failed."
                        )

                        st.code(coverage_response.text)

                except requests.exceptions.ConnectionError:

                    st.error(
                        "Cannot connect to FastAPI backend."
                    )

                except requests.exceptions.Timeout:

                    st.error(
                        "Coverage analysis timed out. Please try again."
                    )

                except requests.exceptions.RequestException as e:

                    st.error(
                        f"Coverage request failed: {str(e)}"
                    )


# --------------------------------------------------
# PLAYWRIGHT AUTOMATION POPUP
# --------------------------------------------------

@st.dialog("🎭 Playwright Test Automation", width="large")
def show_playwright_popup():

    test_cases = st.session_state.get("test_cases", [])

    if not test_cases:
        st.warning("Please generate test cases first.")
        return

    st.write(
        "Select the manual test cases you want to automate."
    )

    language = st.selectbox(
        "Programming Language",
        options=["typescript", "javascript"],
        format_func=lambda x: x.capitalize(),
        key="playwright_language"
    )

    test_case_options = {}

    for index, case in enumerate(test_cases):

        case_id = case.get(
            "test_case_id",
            f"TC_{index + 1:03d}"
        )

        title = case.get("title", "Test Case")

        label = f"{case_id} — {title}"

        if label in test_case_options:
            label = f"{label} (Case {index + 1})"

        test_case_options[label] = case

    selected_labels = st.multiselect(
        "Select Test Cases",
        options=list(test_case_options.keys()),
        key="playwright_selected_cases"
    )

    if st.button(
        "🚀 Generate Playwright Scripts",
        type="primary",
        use_container_width=True
    ):

        if not selected_labels:
            st.warning("Please select at least one test case.")

        else:

            selected_test_cases = [
                test_case_options[label]
                for label in selected_labels
            ]

            try:

                with st.spinner(
                    "Generating Playwright automation..."
                ):

                    response = requests.post(
                        f"{API_URL}/generate-playwright",
                        json={
                            "test_cases": selected_test_cases,
                            "language": language
                        },
                        timeout=300
                    )

                if response.status_code == 200:

                    result = response.json()

                    st.session_state["playwright_automation"] = (
                        result.get("automation", {})
                    )

                    st.success(
                        "Playwright scripts generated successfully!"
                    )

                else:
                    st.error("Playwright generation failed.")
                    st.code(response.text)

            except requests.exceptions.ConnectionError:
                st.error("Cannot connect to FastAPI backend.")

            except requests.exceptions.Timeout:
                st.error("Generation timed out. Please try again.")

            except requests.exceptions.RequestException as e:
                st.error(f"Request failed: {str(e)}")

    # Display generated code
    automation = st.session_state.get(
        "playwright_automation"
    )

    if automation:

        st.divider()

        st.subheader("Generated Automation Code")

        generated_code = automation.get("code", "")

        file_extension = (
            "ts"
            if automation.get("language") == "typescript"
            else "js"
        )

        st.code(
            generated_code,
            language=automation.get("language", "typescript")
        )

        st.download_button(
            "⬇️ Download Playwright Script",
            data=generated_code,
            file_name=f"generated_tests.{file_extension}",
            mime="text/plain",
            use_container_width=True
        )

        for note in automation.get("notes", []):
            st.warning(note)

        for assumption in automation.get("assumptions", []):
            st.info(assumption)

        st.caption(
            "Review TODO placeholders and configure application "
            "details before executing the scripts."
        )


# Open popup when navigation button is clicked
if st.session_state.get("show_playwright_popup", False):

    show_playwright_popup()

    st.session_state["show_playwright_popup"] = False

# --------------------------------------------------
# DISPLAY GENERATED TEST CASES
# --------------------------------------------------

if "test_cases" in st.session_state:

    test_cases = st.session_state["test_cases"]

    st.divider()

    header_col, button_col = st.columns([4, 1])

    with header_col:
        st.subheader(
            f"📋 Generated Test Cases ({len(test_cases)})"
        )

    with button_col:
        if st.button(
            "🎭 Playwright Automation",
            use_container_width=True,
            key="open_playwright_popup"
        ):
            st.session_state["show_playwright_popup"] = True
            st.rerun()
    # --------------------------------------------------
    # Display each test case
    # --------------------------------------------------

    for index, test_case in enumerate(test_cases):

        test_case_id = test_case.get(
            "test_case_id",
            f"TC_{index + 1:03d}"
        )

        title = test_case.get(
            "title",
            "Test Case"
        )

        priority = test_case.get(
            "priority",
            ""
        )

        severity = test_case.get(
            "severity",
            ""
        )


        # --------------------------------------------------
        # Expandable test case
        # --------------------------------------------------

        with st.expander(
            f"🧪 {test_case_id} — {title}",
            expanded=(index == 0)
        ):

            # ----------------------------------------------
            # Test Case information
            # ----------------------------------------------

            col1, col2, col3, col4 = st.columns(4)


            with col1:

                st.markdown(
                    "**Requirement ID**"
                )

                st.write(
                    test_case.get(
                        "requirement_id",
                        ""
                    )
                )


            with col2:

                st.markdown(
                    "**Priority**"
                )

                st.write(priority)


            with col3:

                st.markdown(
                    "**Severity**"
                )

                st.write(severity)


            with col4:

                st.markdown(
                    "**Test Result**"
                )

                st.write(
                    test_case.get(
                        "test_results",
                        "Not Executed"
                    )
                )


            # ----------------------------------------------
            # Description
            # ----------------------------------------------

            st.markdown(
                "**Description / Preconditions**"
            )

            st.info(
                test_case.get(
                    "description",
                    ""
                )
            )


            # ----------------------------------------------
            # Test Steps Table
            # ----------------------------------------------

            st.markdown(
                "**Test Steps**"
            )


            steps = test_case.get(
                "steps",
                []
            )


            if steps:

                table_data = []


                for step_number, step in enumerate(
                    steps,
                    start=1
                ):

                    table_data.append(
                        {
                            "Step": step_number,
                            "Test Step": step.get(
                                "step",
                                ""
                            ),
                            "Test Data": step.get(
                                "test_data",
                                ""
                            ),
                            "Expected Result": step.get(
                                "expected_result",
                                ""
                            )
                        }
                    )


                df = pd.DataFrame(
                    table_data
                )


                st.dataframe(
                    df,
                    use_container_width=True,
                    hide_index=True
                )


            else:

                st.warning(
                    "No test steps were generated."
                )


            # ----------------------------------------------
            # Additional information
            # ----------------------------------------------

            st.markdown(
                "**Additional Information**"
            )


            info_col1, info_col2, info_col3 = (
                st.columns(3)
            )


            with info_col1:

                st.markdown(
                    "**Defect ID**"
                )

                st.write(
                    test_case.get(
                        "defect_id",
                        ""
                    ) or "—"
                )


            with info_col2:

                st.markdown(
                    "**Assignee**"
                )

                st.write(
                    test_case.get(
                        "assignee",
                        ""
                    ) or "—"
                )


            with info_col3:

                st.markdown(
                    "**Comment**"
                )

                st.write(
                    test_case.get(
                        "comment",
                        ""
                    ) or "—"
                )
