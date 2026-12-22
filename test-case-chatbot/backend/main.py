from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel

from backend.ai_service import (
    generate_test_cases,
    analyze_requirement,
    analyze_test_coverage,
    generate_missing_test_cases,
    generate_playwright_tests,
    GeminiServiceError
)
from backend.excel_exporter import export_test_cases_to_excel
import os
import uuid
import requests


app = FastAPI()


class Requirement(BaseModel):
    requirement: str


class ExcelRequest(BaseModel):
    test_cases: list

class CoverageRequest(BaseModel):
    requirement: str
    test_cases: list

@app.get("/")
def home():

    return {
        "message": "Test Case Generator API is running"
    }

class MissingTestCasesRequest(BaseModel):
    requirement: str
    existing_test_cases: list
    coverage_gaps: list

from typing import Any

class PlaywrightGenerationRequest(BaseModel):
    test_cases: list[dict[str, Any]]
    language: str = "typescript"
# ---------------------------------------
# Analys the requirment
# ---------------------------------------

@app.post("/analyze-requirement")
def analyze(requirement: Requirement):

    try:

        analysis = analyze_requirement(
            requirement.requirement
        )

        return {
            "analysis": analysis
        }

    except Exception as e:

        print("ERROR:", str(e))

        raise HTTPException(
            status_code=500,
            detail=str(e)
        )
# ---------------------------------------
# Generate test cases using Gemini
# ---------------------------------------

@app.post("/generate-testcases")
def generate(requirement: Requirement):

    try:

        test_cases = generate_test_cases(
            requirement.requirement
        )

        return {
            "test_cases": test_cases
        }

    except Exception as e:

        print("ERROR:", str(e))

        raise HTTPException(
            status_code=500,
            detail=str(e)
        )


# ---------------------------------------
# Create Excel from EXISTING test cases
# ---------------------------------------

@app.post("/generate-excel")
def generate_excel(request: ExcelRequest):

    try:

        # Create generated folder
        os.makedirs(
            "generated",
            exist_ok=True
        )

        # Unique temporary filename
        filename = (
            f"test_cases_{uuid.uuid4().hex}.xlsx"
        )

        output_path = os.path.join(
            "generated",
            filename
        )

        # Create Excel using the SAME test cases
        export_test_cases_to_excel(
            request.test_cases,
            output_path
        )

        return FileResponse(
            path=output_path,
            filename="Generated_Test_Cases.xlsx",
            media_type=(
                "application/vnd.openxmlformats-"
                "officedocument.spreadsheetml.sheet"
            )
        )

    except Exception as e:

        print("EXCEL ERROR:", str(e))

        raise HTTPException(
            status_code=500,
            detail=str(e)
        )

    # ---------------------------------------
# REQUIREMENT COVERAGE ANALYSIS
# ---------------------------------------

@app.post("/analyze-coverage")
def analyze_coverage(request: CoverageRequest):

    try:
        if not request.requirement.strip():
            raise HTTPException(
                status_code=400,
                detail="Requirement cannot be empty."
            )

        if not request.test_cases:
            raise HTTPException(
                status_code=400,
                detail="Test cases cannot be empty."
            )

        coverage = analyze_test_coverage(
            request.requirement,
            request.test_cases
        )

        return {
            "coverage": coverage
        }

    except GeminiServiceError as e:
        raise HTTPException(
            status_code=e.status_code,
            detail=str(e)
        )

    except HTTPException:
        raise

    except Exception as e:
        print("COVERAGE ANALYSIS ERROR:", str(e))

        raise HTTPException(
            status_code=500,
            detail="Coverage analysis failed."
        )

 # --------------------------------------------------
# GENERATE MISSING TEST CASES
# --------------------------------------------------

@app.post("/generate-missing-testcases")
def generate_missing_testcases_endpoint(
    request: MissingTestCasesRequest
):
    try:
        if not request.requirement.strip():
            raise HTTPException(
                status_code=400,
                detail="Requirement cannot be empty."
            )

        if not request.coverage_gaps:
            raise HTTPException(
                status_code=400,
                detail="No coverage gaps provided."
            )

        missing_test_cases = generate_missing_test_cases(
            request.requirement,
            request.existing_test_cases,
            request.coverage_gaps
        )

        return {
            "missing_test_cases": missing_test_cases,
            "total_generated": len(missing_test_cases)
        }

    except GeminiServiceError as e:
        raise HTTPException(
            status_code=e.status_code,
            detail=str(e)
        )

    except ValueError as e:
        raise HTTPException(
            status_code=400,
            detail=str(e)
        )

    except HTTPException:
        raise

    except Exception as e:
        print("MISSING TEST CASE GENERATION ERROR:", str(e))
        raise HTTPException(
            status_code=500,
            detail="Missing test case generation failed."
        )




# --------------------------------------------------
# PLAYWRIGHT SERVICE CONNECTION
# --------------------------------------------------

PLAYWRIGHT_EXECUTION_ENABLED = (
    os.getenv("PLAYWRIGHT_EXECUTION_ENABLED", "false").strip().lower()
    == "true"
)


def check_playwright_execution_enabled():
    if not PLAYWRIGHT_EXECUTION_ENABLED:
        raise HTTPException(
            status_code=503,
            detail=(
                "Playwright execution is temporarily disabled. "
                "Script generation is still available."
            )
        )


@app.get("/playwright-health")
def playwright_health():

    check_playwright_execution_enabled()

    playwright_url = "http://127.0.0.1:3001/health"

    try:
        response = requests.get(
            playwright_url,
            timeout=5
        )

        response.raise_for_status()

        return {
            "status": "success",
            "message": "FastAPI successfully connected to Playwright.",
            "playwright_service": response.json()
        }

    except requests.exceptions.RequestException as error:
        raise HTTPException(
            status_code=503,
            detail=f"Playwright service unavailable: {str(error)}"
        )


# --------------------------------------------------
# PLAYWRIGHT TEST EXECUTION
# --------------------------------------------------

@app.post("/run-playwright-sample")
def run_playwright_sample():

    check_playwright_execution_enabled()

    playwright_url = "http://127.0.0.1:3001/run-sample-test"

    service_token = os.environ.get("PLAYWRIGHT_SERVICE_TOKEN")

    if not service_token:
        raise HTTPException(
            status_code=500,
            detail="Playwright service token is not configured."
        )

    try:
        response = requests.post(
            playwright_url,
            json={},
            headers={
                "X-Playwright-Token": service_token
            },
            timeout=75
        )

        response.raise_for_status()

        result = response.json()

        return {
            "status": result.get("status", "unknown"),
            "message": "Playwright execution completed.",
            "execution_report": result.get("report"),
            "output": result.get("output"),
            "error": result.get("error")
        }

    except requests.exceptions.Timeout:
        raise HTTPException(
            status_code=504,
            detail="Playwright execution timed out."
        )

    except requests.exceptions.RequestException as error:
        raise HTTPException(
            status_code=503,
            detail=f"Playwright service error: {str(error)}"
        )

# --------------------------------------------------
# GENERATE PLAYWRIGHT AUTOMATION SCRIPTS
# --------------------------------------------------

@app.post("/generate-playwright")
def generate_playwright(request: PlaywrightGenerationRequest):

    try:
        if not request.test_cases:
            raise HTTPException(
                status_code=400,
                detail="Test cases cannot be empty."
            )

        result = generate_playwright_tests(
            request.test_cases,
            request.language
        )

        return {
            "status": "success",
            "message": "Playwright scripts generated successfully.",
            "automation": result
        }

    except GeminiServiceError as e:
        raise HTTPException(
            status_code=e.status_code,
            detail=str(e)
        )

    except ValueError as e:
        raise HTTPException(
            status_code=400,
            detail=str(e)
        )

    except HTTPException:
        raise

    except Exception as e:
        print("PLAYWRIGHT GENERATION ERROR:", str(e))

        raise HTTPException(
            status_code=500,
            detail="Playwright script generation failed."
        )
