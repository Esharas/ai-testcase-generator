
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

def generate_test_cases(requirement: str):

    prompt = """
You are an expert QA engineer.

Generate detailed software test cases for this requirement:

{requirement}

Generate positive, negative, and boundary/edge test cases.

Return ONLY valid JSON.

The JSON must be an array of test case objects.

Each test case must have exactly these fields:

[
  {{
    "test_case_id": "TC_001",
    "requirement_id": "REQ_001",
    "title": "Test case title",
    "description": "Preconditions and description",
    "steps": [
      {{
        "step": "1. First test step",
        "test_data": "Test data",
        "expected_result": "Expected result"
      }}
    ],
    "test_results": "Not Executed",
    "priority": "High",
    "severity": "Major",
    "defect_id": "",
    "assignee": "",
    "comment": ""
  }}
]

COVERAGE RULES:

- Analyze the requirement deeply before generating test cases.
- Generate comprehensive test coverage.
- Prefer 25-50 test cases for complex requirements when justified.
- Do not artificially stop at 20 test cases.
- Do not generate test cases just to increase the count.
- Every test case must cover a meaningful scenario or risk.
- Do not create duplicate or nearly identical test cases.
- Important business rules must have positive and negative coverage.
- Include boundary conditions.
- Include failure and recovery scenarios.
- Cover every relevant testing angle.

TESTING CATEGORIES:

Consider all the following categories.
Only include categories relevant to the requirement.

1. Positive / happy path
2. Negative scenarios
3. Boundary values
4. Equivalence partitioning
5. Mandatory field validation
6. Empty/null values
7. Invalid data formats
8. Minimum values
9. Maximum values
10. Special characters
11. Business rules
12. Authentication
13. Authorization
14. Different user roles
15. Security
16. API manipulation
17. Data integrity
18. Database validation
19. Integration
20. Error handling
21. Network failures
22. Timeout scenarios
23. Recovery scenarios
24. Duplicate requests
25. Double-click / repeated submission
26. Concurrency
27. Session timeout
28. Performance
29. Browser compatibility
30. Mobile compatibility
31. Accessibility
32. Localization
33. Date/time handling
34. Regression scenarios
35. Usability

FOR EVERY TEST CASE:

- Give a unique test case ID.
- Give a meaningful title.
- Include the requirement ID.
- Provide preconditions and description.
- Provide clear and executable test steps.
- Each test case should contain 3 to 7 detailed test steps.
- Provide appropriate test data.
- Provide expected results.
- Assign priority.
- Assign severity.
- Avoid duplicate or nearly identical test cases.

Return ONLY valid JSON.
Do not return Markdown.
Do not return ```json.
Return only the JSON array.
""".replace("{requirement}", requirement)

    return call_gemini(prompt)
