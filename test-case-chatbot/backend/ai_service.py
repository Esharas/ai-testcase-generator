
import os
import json

from dotenv import load_dotenv
from google import genai
from google.genai import errors


# --------------------------------------------------
# CONFIGURATION
# --------------------------------------------------

load_dotenv()

API_KEY = os.getenv("GEMINI_API_KEY")

if not API_KEY:
    raise ValueError("GEMINI_API_KEY is not set")

MODEL = "gemini-3.6-flash"

# Create one client and reuse it
client = genai.Client(api_key=API_KEY)


# --------------------------------------------------
# CUSTOM ERROR HANDLING
# --------------------------------------------------

class GeminiServiceError(Exception):

    def __init__(self, status_code, message):
        self.status_code = status_code
        super().__init__(message)


# --------------------------------------------------
# SHARED GEMINI FUNCTION
# --------------------------------------------------

def call_gemini(prompt):

    try:

        response = client.models.generate_content(
            model=MODEL,
            contents=prompt,
            config={
                "response_mime_type": "application/json"
            }
        )

        if not response.text:
            raise GeminiServiceError(
                502,
                "Gemini returned an empty response."
            )

        try:
            return json.loads(response.text)

        except json.JSONDecodeError as e:
            raise GeminiServiceError(
                502,
                "Gemini returned invalid JSON. Please try again."
            ) from e

    except errors.APIError as e:

        status_code = getattr(e, "code", 500) or 500
        message = getattr(e, "message", str(e))

        if status_code == 429:
            raise GeminiServiceError(
                429,
                "Gemini API quota or rate limit exceeded. "
                "Please wait and try again. Check your Google AI Studio usage."
            ) from e

        if status_code in (500, 502, 503, 504, 529):
            raise GeminiServiceError(
                503,
                "Gemini is temporarily unavailable. Please try again later."
            ) from e

        raise GeminiServiceError(
            status_code,
            f"Gemini API error: {message}"
        ) from e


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
