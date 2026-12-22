import os
import json
import requests
from pathlib import Path

from dotenv import load_dotenv


# --------------------------------------------------
# CONFIGURATION
# --------------------------------------------------

# Load the .env file from the project root, regardless of the
# directory from which the backend is started.
PROJECT_ROOT = Path(__file__).resolve().parent.parent
load_dotenv(dotenv_path=PROJECT_ROOT / ".env")

OPENROUTER_API_KEY = os.getenv("OPENROUTER_API_KEY")
OPENROUTER_MODEL = os.getenv("OPENROUTER_MODEL", "openrouter/free")
OPENROUTER_URL = "https://openrouter.ai/api/v1/chat/completions"

if not OPENROUTER_API_KEY:
    raise ValueError("OPENROUTER_API_KEY is not set. Add it to the project .env file.")


# --------------------------------------------------
# LEGACY GEMINI CONFIGURATION - KEPT FOR FUTURE USE
# Gemini is disabled. The application currently uses OpenRouter.
# Uncomment and restore the relevant code if you switch back.
# --------------------------------------------------

# from google import genai
# from google.genai import errors
#
# GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
# GEMINI_MODEL = "gemini-3.6-flash"
#
# if not GEMINI_API_KEY:
#     raise ValueError("GEMINI_API_KEY is not set")
#
# gemini_client = genai.Client(api_key=GEMINI_API_KEY)


# --------------------------------------------------
# CUSTOM ERROR HANDLING
# --------------------------------------------------

class GeminiServiceError(Exception):
    """Backward-compatible service error used by backend/main.py.

    The class name is retained so the existing FastAPI imports and
    exception handling continue to work after moving to OpenRouter.
    """

    def __init__(self, status_code, message):
        self.status_code = status_code
        super().__init__(message)


# Generic alias for any future provider-neutral code.
AIServiceError = GeminiServiceError


# --------------------------------------------------
# SHARED OPENROUTER FUNCTION
# --------------------------------------------------

def call_openrouter(prompt):
    """Send a prompt to OpenRouter and parse its JSON response."""

    headers = {
        "Authorization": f"Bearer {OPENROUTER_API_KEY}",
        "Content-Type": "application/json",
    }

    # Optional application identification headers recommended by OpenRouter.
    # These are not required for the API request to work.
    headers["X-Title"] = "AI Test Case Generator"

    payload = {
        "model": OPENROUTER_MODEL,
        "messages": [
            {
                "role": "system",
                "content": (
                    "You are a professional software QA assistant. "
                    "Follow the user's requested output format exactly. "
                    "When JSON is requested, return valid JSON only, "
                    "without Markdown fences or explanatory text."
                ),
            },
            {"role": "user", "content": prompt},
        ],
        "temperature": 0.2,
    }

    try:
        response = requests.post(
            OPENROUTER_URL,
            headers=headers,
            json=payload,
            timeout=300,
        )

        if not response.ok:
            try:
                error_data = response.json()
                error_message = (
                    error_data.get("error", {}).get("message")
                    or response.text[:1000]
                )
            except (ValueError, AttributeError):
                error_message = response.text[:1000] or response.reason

            status_code = response.status_code
            print("\n========== OPENROUTER API ERROR ==========")
            print("Model:", OPENROUTER_MODEL)
            print("Status code:", status_code)
            print("Error message:", error_message)
            print("==========================================\n")

            if status_code in (401, 403):
                raise GeminiServiceError(
                    status_code,
                    "OpenRouter authentication failed. Check OPENROUTER_API_KEY.",
                )

            if status_code == 402:
                raise GeminiServiceError(
                    402,
                    "OpenRouter reports insufficient credits or payment is required "
                    "for the selected model. Check your OpenRouter credits and model.",
                )

            if status_code == 429:
                raise GeminiServiceError(
                    429,
                    "OpenRouter rate limit reached. Please wait and try again, "
                    "or check the selected model's free-tier limits.",
                )

            if status_code in (500, 502, 503, 504, 529):
                raise GeminiServiceError(
                    503,
                    f"OpenRouter or the selected model is temporarily unavailable: {error_message}",
                )

            raise GeminiServiceError(
                status_code,
                f"OpenRouter API error: {error_message}",
            )

        try:
            response_data = response.json()
        except ValueError as e:
            raise GeminiServiceError(
                502,
                "OpenRouter returned a response that was not valid JSON.",
            ) from e

        choices = response_data.get("choices") or []
        if not choices:
            raise GeminiServiceError(
                502,
                "OpenRouter returned no response choices. Please try again.",
            )

        message = choices[0].get("message") or {}
        content = message.get("content")

        # Some providers return content as a list of text blocks.
        if isinstance(content, list):
            content = "".join(
                item.get("text", "") if isinstance(item, dict) else str(item)
                for item in content
            )

        if not isinstance(content, str) or not content.strip():
            raise GeminiServiceError(
                502,
                "OpenRouter returned an empty AI response.",
            )

        cleaned_content = content.strip()

        # Be tolerant if a model wraps JSON in Markdown fences despite
        # the strict JSON instructions in the prompts.
        if cleaned_content.startswith("```"):
            cleaned_content = cleaned_content.replace("```json", "", 1)
            cleaned_content = cleaned_content.replace("```", "", 1)
            if cleaned_content.rstrip().endswith("```"):
                cleaned_content = cleaned_content.rstrip()[:-3]
            cleaned_content = cleaned_content.strip()

        try:
            return json.loads(cleaned_content)
        except json.JSONDecodeError as e:
            print("OPENROUTER returned non-JSON content:", cleaned_content[:1000])
            raise GeminiServiceError(
                502,
                "The AI provider returned invalid JSON. Please try again.",
            ) from e

    except requests.exceptions.Timeout as e:
        raise GeminiServiceError(
            504,
            "The request to OpenRouter timed out. Please try again.",
        ) from e

    except requests.exceptions.RequestException as e:
        raise GeminiServiceError(
            503,
            f"Could not connect to OpenRouter: {str(e)}",
        ) from e


# Keep the old function name so all existing analysis and generation
# functions continue working without changing their prompts or call sites.
def call_gemini(prompt):
    # Legacy function name only; requests are now sent to OpenRouter.
    return call_openrouter(prompt)


# --------------------------------------------------
# LEGACY GEMINI REQUEST IMPLEMENTATION - COMMENTED OUT
# Kept here for reference; it is not executed.
# --------------------------------------------------

# def call_gemini_legacy(prompt):
#     try:
#         response = gemini_client.models.generate_content(
#             model=GEMINI_MODEL,
#             contents=prompt,
#             config={"response_mime_type": "application/json"},
#         )
#         if not response.text:
#             raise GeminiServiceError(502, "Gemini returned an empty response.")
#         return json.loads(response.text)
#     except errors.APIError as e:
#         status_code = getattr(e, "code", 500) or 500
#         message = getattr(e, "message", str(e))
#         raise GeminiServiceError(status_code, f"Gemini API error: {message}") from e
#     except json.JSONDecodeError as e:
#         raise GeminiServiceError(502, "Gemini returned invalid JSON.") from e


# --------------------------------------------------
# REQUIREMENT ANALYSIS
# --------------------------------------------------

def analyze_requirement(requirement: str):

    prompt = """
You are a senior QA engineer and requirements analyst.

Analyze the following software requirement for quality,
completeness, clarity, ambiguity, and testability.

REQUIREMENT:
{requirement}

Evaluate the requirement against:

1. Clarity
2. Completeness
3. Testability
4. Ambiguity
5. Missing business rules
6. Missing validation rules
7. Missing error handling
8. Missing boundary conditions
9. Missing acceptance criteria

Give a quality score from 0 to 100.

Use this scale:

90-100 = Excellent
75-89 = Good
50-74 = Needs Improvement
0-49 = Poor

Return ONLY valid JSON.

Use exactly this structure:

{{
    "quality_score": 75,
    "quality_level": "Good",
    "strengths": ["..."],
    "issues": ["..."],
    "missing_information": ["..."],
    "ambiguities": ["..."],
    "recommended_improvements": ["..."],
    "questions_for_product_owner": ["..."],
    "testability": "Partially Testable"
}}

Do not generate test cases.
Focus only on requirement quality analysis.
""".replace("{requirement}", requirement)

    return call_gemini(prompt)


# --------------------------------------------------
# GENERATE TEST CASES
# --------------------------------------------------


# --------------------------------------------------
# GENERATE HIGH-QUALITY TEST CASES
# --------------------------------------------------

def generate_test_cases(requirement: str):

    prompt = """

Your task is to generate comprehensive, professional,
high-quality software test cases from the requirement provided.

REQUIREMENT:
{requirement}

==================================================
1. UNDERSTAND THE REQUIREMENT
==================================================

Before generating test cases:

- Understand the business purpose and expected functionality.
- Identify the actors, inputs, outputs, and business rules.
- Identify functional and non-functional requirements.
- Identify validations, dependencies, and system interactions.
- Identify possible failure scenarios and risks.
- Identify missing information and assumptions.
- Break complex requirements into meaningful test scenarios.

Do not invent requirements, business rules, API endpoints,
user roles, technologies, or system behavior.

When information is missing, use reasonable assumptions
only when necessary. Clearly identify assumptions in the
test case description or comment.

==================================================
2. TESTING CATEGORIES - ALL 45 MUST BE CONSIDERED
==================================================

Evaluate the requirement against ALL 45 testing categories.

Do not skip categories during your evaluation.

FUNCTIONAL TESTING AND TEST DESIGN TECHNIQUES

1. Positive / Happy Path Testing
2. Negative Testing
3. Boundary Value Analysis
4. Equivalence Partitioning
5. Decision Table Testing
6. State Transition Testing
7. Pairwise / Combinatorial Testing

FIELD VALIDATION AND BUSINESS RULE TESTING

8. Mandatory Field Validation
9. Optional Field Validation
10. Empty / Null / Missing Values
11. Invalid Data Formats
12. Minimum Value Validation
13. Maximum Value Validation
14. Special Characters
15. Business Rule Validation
16. Cross-field Validation

AUTHENTICATION AND SECURITY TESTING

17. Authentication Testing
18. Authorization Testing
19. Role-Based Access Control
20. Session Management
21. Security Testing

API, DATABASE AND INTEGRATION TESTING

22. API Testing
23. API Parameter Manipulation
24. Database Validation
25. Data Integrity Testing
26. Data Migration Testing
27. Integration Testing

ERROR HANDLING AND RELIABILITY TESTING

28. Error Handling
29. Network Failure Testing
30. Timeout Handling
31. Recovery Testing
32. Duplicate Requests
33. Double-click / Repeated Submission
34. Concurrency Testing

PERFORMANCE TESTING

35. Performance Testing
36. Load Testing
37. Stress Testing

PLATFORM AND USER EXPERIENCE TESTING

38. Browser Compatibility
39. Mobile Compatibility
40. Responsive UI Testing
41. Accessibility Testing
42. Localization / Internationalization
43. Date / Time / Timezone Handling
44. Regression Testing
45. Usability Testing

IMPORTANT CATEGORY SELECTION RULES:

- Consider all 45 categories.
- Determine whether each category is applicable to the
  requirement and available system context.
- Generate test cases only for relevant categories.
- A category may produce zero, one, or multiple test cases.
- Do not force irrelevant test cases.
- Do not invent browsers, devices, APIs, roles, performance
  targets, or integrations that are not established by context.
- If a category needs more information, do not assume it
  is supported by the system.
- Prioritize meaningful coverage over the total number
  of test cases.

==================================================
3. ADDITIONAL ADVANCED TESTING CONSIDERATIONS
==================================================

Where relevant, also consider:

- AI / ML model validation
- AI hallucination and output consistency
- Prompt injection testing
- Privacy and data protection
- Audit logging
- Observability and monitoring
- Cross-browser automation
- Disaster recovery
- Backward compatibility
- Installation and upgrade testing

Only apply these advanced considerations when relevant
to the requirement and system context.

==================================================
4. TEST CASE GENERATION RULES
==================================================

Generate comprehensive test coverage.

Include relevant:

- Positive scenarios
- Negative scenarios
- Boundary scenarios
- Validation scenarios
- Business rule scenarios
- Error scenarios
- Failure and recovery scenarios
- Integration scenarios
- Security scenarios
- Data integrity scenarios
- User experience scenarios

For complex requirements, generate approximately
25-50 test cases when justified.

For simple requirements, generate an appropriate smaller
number of test cases.

Never generate unnecessary test cases just to increase
the count.

Every test case must:

- Have a unique test case ID.
- Have a meaningful and understandable title.
- Reference the requirement ID.
- Contain a clear description and preconditions.
- Include 3-7 detailed executable test steps.
- Include appropriate test data.
- Include specific and measurable expected results.
- Have an appropriate priority and severity.
- Cover a meaningful scenario.
- Avoid duplicate or nearly identical scenarios.

==================================================
5. TEST CASE PRIORITY
==================================================

Use these priority levels:

- Critical: Essential business functionality or severe risk.
- High: Important functionality or significant risk.
- Medium: Normal functionality or moderate risk.
- Low: Minor functionality or low risk.

==================================================
6. TEST CASE SEVERITY
==================================================

Use these severity levels:

- Critical: System-wide failure or severe business impact.
- Major: Important functionality is broken.
- Moderate: Functionality is partially affected.
- Minor: Small issue with limited impact.

Assign severity based on the potential impact of failure,
not simply based on test case priority.

==================================================
7. OUTPUT FORMAT - STRICT JSON
==================================================

Return ONLY a valid JSON array.

Every test case must have exactly these fields:

[
  {
    "test_case_id": "TC_001",
    "requirement_id": "REQ_001",
    "title": "Verify successful user login",
    "description": "Precondition: A registered active user exists.",
    "steps": [
      {
        "step": "1. Open the login page.",
        "test_data": "Application login URL",
        "expected_result": "Login page is displayed."
      },
      {
        "step": "2. Enter valid credentials.",
        "test_data": "Valid registered username and password",
        "expected_result": "Credentials are accepted."
      },
      {
        "step": "3. Click the Login button.",
        "test_data": "N/A",
        "expected_result": "User is successfully authenticated."
      }
    ],
    "test_results": "Not Executed",
    "priority": "High",
    "severity": "Major",
    "defect_id": "",
    "assignee": "",
    "comment": ""
  }
]

STRICT OUTPUT RULES:

- Return a JSON array, not a JSON object.
- Use exactly the specified field names.
- Do not add additional fields.
- Every test case must contain all specified fields.
- Every step must contain step, test_data, and expected_result.
- Use "Not Executed" for test_results.
- Use an empty string for defect_id, assignee, and comment.
- Ensure all test case IDs are unique.
- Ensure the JSON is syntactically valid.
- Do not include Markdown formatting.
- Do not include explanations outside the JSON.
- Do not return code fences.
- Do not include trailing commas.

Generate professional test cases suitable for a real
enterprise software QA team.
""".replace("{requirement}", requirement)

    return call_gemini(prompt)




# --------------------------------------------------
# REQUIREMENT COVERAGE ANALYSIS
# --------------------------------------------------

def analyze_test_coverage(requirement: str, test_cases: list):

    requirement_data = json.dumps(
        requirement,
        ensure_ascii=False
    )

    test_cases_data = json.dumps(
        test_cases,
        ensure_ascii=False
    )

    prompt = """
You are a Senior QA Engineer, Software Test Architect,
and Requirement Traceability Specialist.

Your task is to perform a rigorous requirement coverage
analysis of the supplied test cases.

Your analysis must be accurate, evidence-based, consistent,
and suitable for a professional commercial QA platform.

ORIGINAL REQUIREMENT:
""" + requirement_data + """

GENERATED TEST CASES:
""" + test_cases_data + """

==================================================
1. REQUIREMENT BREAKDOWN
==================================================

Break the original requirement into individual, meaningful,
testable requirement statements.

Identify explicitly stated requirements relating to:

- Functional behavior
- Business rules
- Mandatory fields
- Input validation
- Positive scenarios
- Negative scenarios
- Boundary conditions
- Error handling
- Security
- Data handling
- Integration
- Non-functional requirements

Rules:

- Do not invent requirements.
- Do not treat recommendations as original requirements.
- Avoid splitting one requirement into unnecessary duplicates.
- Preserve the original meaning.
- Identify unclear or ambiguous requirement wording.

==================================================
2. REQUIREMENT COVERAGE EVALUATION
==================================================

Evaluate every requirement statement against the actual
test case steps, test data, and expected results.

Use only these coverage statuses:

- Covered
- Partially Covered
- Not Covered

Covered:
The supplied test cases adequately verify the requirement.

Partially Covered:
At least one meaningful aspect is tested, but an important
part of the same requirement remains untested.

Not Covered:
No supplied test case adequately verifies the requirement.

IMPORTANT CONSISTENCY RULES:

- A test case title alone is not sufficient evidence.
- Evaluate actual test steps and expected results.
- Every supporting test case ID must exist in the input.
- Never invent supporting test case IDs.
- Do not mark a requirement Covered if important aspects
  of that same requirement remain untested.
- If a requirement is Covered, its missing_scenarios
  must be an empty array.
- If a requirement is Partially Covered or Not Covered,
  explain the remaining gaps in missing_scenarios.
- Do not downgrade coverage merely because optional,
  speculative, or unrelated scenarios are absent.
- Do not treat a recommendation as a mandatory requirement.

For example:

If the requirement states that email and password are mandatory,
test cases checking each field separately provide evidence
for mandatory-field validation.

A test where both fields are blank can be a useful additional
scenario, but do not automatically treat it as a separate
requirement unless the original wording or expected behavior
makes that distinction necessary.

==================================================
3. COVERAGE SCORE
==================================================

Calculate the overall coverage score as follows:

Covered = 1 point
Partially Covered = 0.5 points
Not Covered = 0 points

Formula:

Coverage score =
(Total points earned / Total requirement statements) * 100

Round to two decimal places.

Coverage levels:

90-100 = Excellent
75-89.99 = Good
50-74.99 = Needs Improvement
0-49.99 = Poor

If there are no identifiable testable requirements:

- Score = 0
- Coverage level = Poor
- Explain why the requirement cannot be evaluated.

The following counts must match the requirement_coverage array:

- total_requirements
- covered
- partially_covered
- not_covered

The coverage score must match the formula exactly.

==================================================
4. IDENTIFY COVERAGE GAPS
==================================================

Identify genuine gaps in the supplied test cases.

Consider relevant categories:

- Missing positive scenarios
- Missing negative scenarios
- Missing boundary scenarios
- Missing business rule validation
- Missing error handling
- Missing security scenarios
- Missing integration scenarios
- Missing state transition scenarios

Only include categories relevant to the original requirement.

Do not report a missing scenario as a coverage gap
if the relevant requirement is already adequately covered.

==================================================
5. UNSUPPORTED ASSUMPTIONS
==================================================

Identify test cases that assume behavior, rules, limits,
or business logic that is not specified in the original
requirement.

Examples:

- Assuming a password must contain uppercase letters,
  lowercase letters, numbers, and special characters
  when no such policy is specified.
- Assuming an account unlocks after a particular duration
  when no duration is specified.
- Assuming successful login resets a failed-attempt counter
  when this behavior is not specified.
- Assuming a specific error message or response code
  when it has not been defined.

For every unsupported assumption:

- Identify the relevant test case ID.
- Describe the unsupported assumption.
- Explain why the requirement does not establish it.
- Recommend clarification or mark it as an additional
  test consideration.

Do not automatically classify a useful additional
security test as an invalid test case.

==================================================
6. ADDITIONAL TESTING RECOMMENDATIONS
==================================================

Suggest valuable scenarios beyond the explicitly stated
requirements.

Keep these separate from requirement coverage scoring.

Examples:

- Additional security testing
- Session management
- Edge cases
- Recovery scenarios
- Accessibility
- Performance

Do not claim these scenarios are mandatory unless
the original requirement specifies them.

Avoid duplicating existing test cases.

==================================================
7. REQUIREMENT CLARITY ANALYSIS
==================================================

Identify unclear, incomplete, or ambiguous requirements.

Examples:

- Password policy is mentioned but its rules are not defined.
- Temporary account lockout is specified without a duration.
- Error handling is requested without defining expected messages.
- Integration behavior is mentioned without defining the interface.

For each issue, provide:

- Related requirement
- Clarity issue
- Suggested clarification question

Do not invent answers to unresolved questions.

==================================================
8. FINAL RECOMMENDATIONS
==================================================

Provide practical recommendations for improving the test suite.

Separate recommendations into:

- Coverage improvements
- Requirement clarification
- Additional quality and security testing

Keep recommendations specific and actionable.

==================================================
9. STRICT JSON OUTPUT
==================================================

Return ONLY one valid JSON object.

Use exactly this structure:

{
  "overall_coverage_score": 81.25,
  "coverage_level": "Good",
  "coverage_summary": {
    "total_requirements": 8,
    "covered": 6,
    "partially_covered": 1,
    "not_covered": 1
  },
  "requirement_coverage": [
    {
      "requirement_item": "Users must enter a valid email address.",
      "coverage_status": "Covered",
      "supporting_test_case_ids": ["TC_001"],
      "coverage_explanation": "The test case verifies the required behavior.",
      "missing_scenarios": []
    }
  ],
  "coverage_gaps": [
    {
      "requirement_item": "Relevant requirement statement",
      "gap_description": "Describe the missing coverage.",
      "recommended_test_scenarios": [
        "Specific additional scenario"
      ]
    }
  ],
  "additional_analysis": {
    "unsupported_assumptions": [
      {
        "test_case_id": "TC_006",
        "assumption": "The password must contain uppercase, lowercase, numbers, and special characters.",
        "reason": "The original requirement mentions a configured password policy but does not define its rules.",
        "recommendation": "Confirm the configured password policy with the product owner."
      }
    ],
    "recommended_additional_scenarios": [
      {
        "related_requirement": "Users can log out securely.",
        "scenario": "Verify that an authenticated session cannot be reused after logout.",
        "reason": "Provides additional session security validation."
      }
    ],
    "requirement_clarity_issues": [
      {
        "requirement_item": "The account must be temporarily locked.",
        "clarity_issue": "The lockout duration is not specified.",
        "clarification_question": "How long should the account remain locked?"
      }
    ]
  },
  "strengths": [
    "Existing coverage strengths"
  ],
  "recommendations": [
    "Specific actionable recommendation"
  ]
}

==================================================
10. STRICT VALIDATION RULES
==================================================

- Return valid JSON only.
- Do not return Markdown or code fences.
- Use only the three permitted coverage statuses.
- Every supporting test case ID must exist in the input.
- Do not invent requirements or test cases.
- Do not count additional recommendations as requirements.
- Do not count unsupported assumptions as requirement gaps
  unless they genuinely prevent verification of a requirement.
- Covered requirements must have an empty missing_scenarios array.
- Partially Covered and Not Covered requirements must
  describe their actual missing coverage.
- Coverage summary counts must match the requirement list.
- Coverage score must match the specified formula.
- Keep additional_analysis separate from coverage scoring.
- Use empty arrays when no findings exist.
- Ensure all JSON keys and values are correctly formatted.
- Do not include any text outside the JSON object.
"""

    return call_gemini(prompt)


# --------------------------------------------------
# GENERATE MISSING TEST CASES
# --------------------------------------------------

def generate_missing_test_cases(
    requirement: str,
    existing_test_cases: list,
    coverage_gaps: list
):

    if not requirement.strip():
        raise ValueError("Requirement cannot be empty.")

    if not coverage_gaps:
        return []

    existing_ids = [
        tc.get("test_case_id", "")
        for tc in existing_test_cases
    ]

    existing_titles = [
        tc.get("title", "")
        for tc in existing_test_cases
    ]

    prompt = f"""
You are a senior software QA engineer.

Your task is to generate ONLY the missing test cases
identified by the requirement coverage analysis.

ORIGINAL REQUIREMENT:
{requirement}

EXISTING TEST CASES:
{json.dumps(existing_test_cases, indent=2)}

IDENTIFIED COVERAGE GAPS:
{json.dumps(coverage_gaps, indent=2)}

EXISTING TEST CASE IDs:
{json.dumps(existing_ids)}

EXISTING TEST CASE TITLES:
{json.dumps(existing_titles)}

STRICT RULES:

1. Generate test cases only for the identified coverage gaps.

2. Do not recreate existing test cases.

3. Do not generate duplicate scenarios with different wording.

4. Every new test case must address at least one identified
   coverage gap.

5. Do not invent business rules that are not defined in
   the original requirement.

6. When an expected result is not defined, use a reasonable
   validation expectation only where it follows directly
   from the requirement. Otherwise clearly identify the
   uncertainty in the test case description or comment.

7. Include positive, negative, boundary, validation,
   integration and security scenarios when relevant
   to the identified gaps.

8. Generate detailed test steps.

9. Each test case should have 3 to 7 steps where appropriate.

10. Use unique test case IDs that do not conflict with
    the existing IDs.

11. Do not modify or reproduce existing test cases.

12. Return only a valid JSON array.

OUTPUT FORMAT:

[
    {{
        "test_case_id": "TC_NEW_001",
        "requirement_id": "REQ_001",
        "title": "Test case title",
        "description": "Preconditions and purpose",
        "steps": [
            {{
                "step": "Action to perform",
                "test_data": "Required test data",
                "expected_result": "Expected outcome"
            }}
        ],
        "test_results": "Not Executed",
        "priority": "High",
        "severity": "Major",
        "defect_id": "",
        "assignee": "",
        "comment": "Coverage gap addressed: ..."
    }}
]

Return an empty JSON array if no valid new test cases
can be generated.
"""

    result = call_gemini(prompt)

    if not isinstance(result, list):
        raise ValueError(
            "AI returned an invalid missing test cases format."
        )

    # Validate generated cases
    validated_cases = []
    used_ids = set(existing_ids)

    for case in result:

        if not isinstance(case, dict):
            continue

        case_id = case.get("test_case_id", "")
        title = case.get("title", "")

        if not case_id or not title:
            continue

        if case_id in used_ids:
            continue

        if not isinstance(case.get("steps"), list):
            continue

        if not case["steps"]:
            continue

        # Preserve the existing Excel-compatible schema
        required_fields = {
            "test_case_id": case_id,
            "requirement_id": case.get("requirement_id", ""),
            "title": title,
            "description": case.get("description", ""),
            "steps": case["steps"],
            "test_results": case.get("test_results", "Not Executed"),
            "priority": case.get("priority", "Medium"),
            "severity": case.get("severity", "Minor"),
            "defect_id": case.get("defect_id", ""),
            "assignee": case.get("assignee", ""),
            "comment": case.get("comment", "")
        }

        validated_cases.append(required_fields)
        used_ids.add(case_id)

    return validated_cases



# --------------------------------------------------
# PLAYWRIGHT AUTOMATION SCRIPT GENERATOR
# --------------------------------------------------

def generate_playwright_tests(
    test_cases: list,
    language: str = "typescript"
):
    """
    Generate Playwright automation scripts
    from existing manual test cases.
    """

    if not test_cases:
        raise ValueError("No test cases provided.")

    language = language.lower().strip()

    if language not in ("typescript", "javascript"):
        raise ValueError(
            "Unsupported language. Use typescript or javascript."
        )

    valid_test_cases = []

    for case in test_cases:

        if not isinstance(case, dict):
            continue

        test_case_id = case.get("test_case_id", "")
        title = case.get("title", "")
        steps = case.get("steps", [])

        if not test_case_id or not title or not steps:
            continue

        valid_test_cases.append({
            "test_case_id": test_case_id,
            "requirement_id": case.get("requirement_id", ""),
            "title": title,
            "description": case.get("description", ""),
            "steps": steps,
            "priority": case.get("priority", "Medium"),
            "severity": case.get("severity", "Minor")
        })

    if not valid_test_cases:
        raise ValueError(
            "No valid test cases found for Playwright generation."
        )

    test_cases_data = json.dumps(
        valid_test_cases,
        ensure_ascii=False,
        indent=2
    )

    if language == "typescript":
        language_instructions = """
Use TypeScript.

Import:
import { test, expect } from '@playwright/test';

Use async/await and Playwright locator APIs.
"""
    else:
        language_instructions = """
Use JavaScript.

Import:
const { test, expect } = require('@playwright/test');

Use async/await and Playwright locator APIs.
"""

    prompt = f"""
You are a Senior QA Automation Engineer and Playwright expert.

Convert the supplied EXISTING MANUAL TEST CASES into
professional Playwright automation scripts.

MANUAL TEST CASES:
{test_cases_data}

PROGRAMMING LANGUAGE:
{language}

LANGUAGE INSTRUCTIONS:
{language_instructions}

AUTOMATION RULES:

1. Generate automation for every supplied test case.

2. Preserve each test case ID and title.

3. Convert manual steps into executable Playwright actions.

4. Prefer accessible locators:
   getByRole(), getByLabel(), getByPlaceholder(), getByText().

5. Use appropriate expect() assertions.

6. Do not invent application URLs, selectors, credentials,
   error messages or business rules.

7. When application details are missing, use clearly
   identified TODO placeholders.

8. Never claim invented selectors are verified.

9. Use test.step() for meaningful actions.

10. Avoid fixed waitForTimeout() calls.

11. Keep tests independent where possible.

12. Never hardcode real passwords, API keys or secrets.

13. Do not silently skip meaningful manual test steps.

14. Explain missing automation information in notes.

15. If an expected result cannot be automated reliably,
    identify it rather than inventing an assertion.

OUTPUT:

Return ONLY one valid JSON object:

{{
    "language": "{language}",
    "framework": "Playwright",
    "test_count": {len(valid_test_cases)},
    "code": "Complete Playwright source code as a string",
    "notes": [],
    "assumptions": []
}}

The code field must contain complete source code.
Include all supplied test cases.
Return valid JSON only, without Markdown fences.
"""

    result = call_openrouter(prompt)

    if not isinstance(result, dict):
        raise ValueError(
            "AI returned an invalid Playwright generation format."
        )

    code = result.get("code")

    if not isinstance(code, str) or not code.strip():
        raise ValueError(
            "Playwright generation returned empty source code."
        )

    return {
        "language": language,
        "framework": "Playwright",
        "test_count": len(valid_test_cases),
        "code": code,
        "notes": result.get("notes", []),
        "assumptions": result.get("assumptions", [])
    }
