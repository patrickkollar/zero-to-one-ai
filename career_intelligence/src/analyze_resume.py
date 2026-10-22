"""
AI analysis of resume source material.

This module analyzes one resume at a time and produces a structured
ResumeAnalysis.

The analysis can optionally be saved as a JSON artifact so that later
Career Intelligence processes can consume the analysis without
re-running the LLM against the original resume.
"""

import argparse
import os
from pathlib import Path

from dotenv import load_dotenv
from openai import OpenAI

from career_intelligence.src.resume_loader import load_resume
from career_intelligence.src.schemas import (
    ResumeAnalysis,
    SourceReference,
)


load_dotenv()


DEFAULT_MODEL = "gpt-5-mini"


def build_resume_analysis_prompt(
    resume_text: str,
    filename: str,
) -> str:
    """
    Build the prompt used to analyze a single resume.
    """

    return f"""
You are analyzing one resume as a source document for a
Career Intelligence system.

Your job is NOT to write a better resume.

Your job is to extract what this resume tells us about the
person and identify what we should investigate further.

Treat the resume as evidence, not unquestioned truth.

RESUME SOURCE:
{filename}

RESUME TEXT:
{resume_text}

Analyze the resume and return the requested structured information.

1. PROFESSIONAL IDENTITY SIGNALS

Identify statements or themes that help describe how this
person presents themselves professionally.

Do not invent an identity that is not supported by the resume.

2. ROLES

Extract the professional roles represented in the resume.

For each role identify:
- employer
- title
- dates if available
- major responsibilities
- scope
- accomplishments explicitly associated with the role

3. CAPABILITY SIGNALS

Identify capabilities that appear to be supported by the
resume.

Focus on what the person appears capable of doing, not merely
keywords appearing in a skills section.

For each capability, classify its relationship to the person's
documented experience:

- DIRECT:
  The resume provides explicit evidence that the person has
  performed this capability.

- TRANSFERABLE:
  The resume provides evidence of structurally similar
  experience that could reasonably transfer to this capability,
  but the exact capability is not directly demonstrated.

- ADJACENT:
  The person has related exposure, supported, partnered with,
  or worked alongside this capability, but the resume does not
  establish that they personally owned or performed it.

- UNKNOWN:
  The resume does not provide enough evidence to establish the
  relationship.

Do not label something "direct" merely because a keyword appears.
Do not label something "transferable" simply because it sounds
related. Preserve uncertainty.

4. ACCOMPLISHMENT SIGNALS

Identify meaningful accomplishments and outcomes.

Prioritize:
- measurable results
- scale
- organizational impact
- business impact
- significant changes
- problems solved

Preserve the language and meaning of the resume rather than
inflating the accomplishment.

5. DEVELOPMENT SIGNALS

Identify areas where the resume suggests the person is
developing or expanding their capabilities.

Only include these when there is reasonable evidence.

6. CAREER DIRECTION SIGNALS

Identify any indications of what the person may be moving
toward professionally.

Do not assume future goals that are not supported by the
resume.

7. PREFERENCE SIGNALS

Identify any explicit or strongly implied preferences about
work, industries, functions, environment, or role type.

Do not invent preferences.

8. REPEATED THEMES

Identify themes that appear repeatedly across the resume.

These are patterns worth considering when building a broader
understanding of the person's career.

9. SIGNIFICANT CLAIMS

Identify claims that appear especially significant and may
deserve deeper investigation.

Examples might include:
- unusually large scope
- major organizational responsibility
- substantial financial impact
- major transformation
- significant leadership responsibility
- unusually strong measurable outcome

Do not decide that these claims are true beyond what the resume
states. Flag them because they appear important.

10. UNCLEAR OR UNDERDEVELOPED CLAIMS

Identify claims that sound important but lack enough detail to
understand the person's actual contribution.

Examples:
- "led transformation" without explaining what changed
- "improved performance" without an outcome
- "managed operations" without scope
- "partnered with executives" without explaining responsibility

11. OPEN QUESTIONS

Create questions that would help a future Career Intelligence
interview understand the person better.

Prioritize questions that could materially change our
understanding of:
- actual responsibility
- scope
- leadership
- decision authority
- accomplishments
- capabilities
- career progression
- business impact

Do not ask generic interview questions.

The questions should be specific to this resume.

GENERAL RULES:

- Do not invent facts.
- Do not infer specific numbers that are not present.
- Do not turn a job title into a capability without supporting evidence.
- Distinguish responsibilities from accomplishments.
- Distinguish claims from evidence.
- Preserve uncertainty where appropriate.
- Do not rewrite the resume.
- Do not evaluate whether the person is a good candidate for a job.
- Do not recommend jobs.
- Do not provide career advice yet.

The goal is to create a useful first-pass intelligence layer
from this single source document.
"""


def analyze_resume(
    resume_path: str | Path,
    model: str = DEFAULT_MODEL,
) -> ResumeAnalysis:
    """
    Load and analyze a single resume.
    """

    resume = load_resume(resume_path)

    api_key = os.getenv("OPENAI_API_KEY")

    if not api_key:
        raise ValueError(
            "OPENAI_API_KEY environment variable is not set."
        )

    client = OpenAI(api_key=api_key)

    prompt = build_resume_analysis_prompt(
        resume_text=resume.text,
        filename=resume.filename,
    )

    response = client.responses.parse(
        model=model,
        input=prompt,
        text_format=ResumeAnalysis,
    )

    analysis = response.output_parsed

    analysis.source = SourceReference(
        source_type="resume",
        source_name=resume.filename,
        location=resume.source_path,
    )

    return analysis


def save_analysis(
    analysis: ResumeAnalysis,
    output_path: str | Path,
) -> None:
    """
    Save a ResumeAnalysis as a JSON artifact.
    """

    output_path = Path(output_path)

    output_path.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    output_path.write_text(
        analysis.model_dump_json(indent=2),
        encoding="utf-8",
    )


def main() -> None:
    """
    Command-line entry point.
    """

    parser = argparse.ArgumentParser(
        description="Analyze a resume for the Career Intelligence Profile."
    )

    parser.add_argument(
        "resume_path",
        help="Path to the PDF or DOCX resume.",
    )

    parser.add_argument(
        "--output",
        help="Optional path for the JSON analysis artifact.",
    )

    parser.add_argument(
        "--model",
        default=DEFAULT_MODEL,
        help=f"OpenAI model to use. Default: {DEFAULT_MODEL}",
    )

    args = parser.parse_args()

    analysis = analyze_resume(
        resume_path=args.resume_path,
        model=args.model,
    )

    if args.output:
        save_analysis(
            analysis=analysis,
            output_path=args.output,
        )

        print(
            f"Analysis saved to: {Path(args.output)}"
        )

    else:
        print(
            analysis.model_dump_json(
                indent=2
            )
        )


if __name__ == "__main__":
    main()