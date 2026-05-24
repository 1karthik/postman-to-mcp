import asyncio
import logging
from pathlib import Path
from typing import Optional

from generator.models import PostmanCollectionData, RuntimeConfig
from generator.generator.project_generator import generate_project
from generator.validation.ssl_checker import (
    SSLCheckResult,
    check_base_url,
    check_pfx_certificate,
    diagnose_ssl_error,
)

logger = logging.getLogger(__name__)


class ValidationResult:
    def __init__(self, passed: bool, issues: list[str], fixes: list[str]):
        self.passed = passed
        self.issues = issues
        self.fixes = fixes


class ValidationAgent:
    """Self-healing validation: generate → launch → test → detect → fix → retry."""

    def __init__(
        self,
        collection: PostmanCollectionData,
        runtime: RuntimeConfig,
        output_dir: str | Path = "./generated_project",
        max_retries: int = 3,
    ):
        self.collection = collection
        self.runtime = runtime
        self.output_dir = Path(output_dir)
        self.max_retries = max_retries
        self.issues: list[str] = []
        self.fixes: list[str] = []

    def validate_pre_generation(self) -> ValidationResult:
        """Pre-generation checks: SSL, URL, config."""
        self.issues = []
        self.fixes = []

        checks = [
            ("Base URL", check_base_url(self.runtime.base_url)),
            ("PFX Certificate", check_pfx_certificate(
                self.runtime.pfx_path, self.runtime.pfx_password
            )),
        ]

        for check_name, result in checks:
            if not result.ok:
                self.issues.append(f"[{check_name}] {result.message}")
                if result.suggestion:
                    self.fixes.append(f"[{check_name}] {result.suggestion}")

        passed = len(self.issues) == 0
        return ValidationResult(
            passed=passed,
            issues=self.issues,
            fixes=self.fixes,
        )

    async def validate_post_generation(self) -> ValidationResult:
        """Post-generation checks: server startup, tool discovery, endpoint tests."""
        from generator.validation.api_tester import MCPTester

        self.issues = []
        self.fixes = []

        tester = MCPTester(self.output_dir, timeout=self.runtime.timeout)
        test_results = await tester.run_all_tests()

        for result in test_results:
            if not result.get("ok"):
                tool = result.get("tool", result.get("test", "unknown"))
                error = result.get("error", "Unknown error")
                self.issues.append(f"[{tool}] {error}")

                # Diagnose SSL errors
                ssl_diag = diagnose_ssl_error(error)
                if ssl_diag.suggestion:
                    self.fixes.append(f"[{tool}] {ssl_diag.suggestion}")

        passed = len(self.issues) == 0
        return ValidationResult(
            passed=passed,
            issues=self.issues,
            fixes=self.fixes,
        )

    def _apply_fix(self, fix: str) -> bool:
        """Apply a suggested fix to the runtime config."""
        fix_lower = fix.lower()

        if "ssl_verify=false" in fix_lower or "ssl_verify" in fix_lower:
            self.runtime.ssl_verify = False
            logger.info("Fix applied: SSL verification disabled")
            return True

        if "ca_bundle" in fix_lower:
            logger.info("Fix requires manual CA bundle configuration")
            return False

        if "password" in fix_lower:
            logger.info("Fix requires manual password correction")
            return False

        if "base_url" in fix_lower:
            logger.info("Fix requires manual base URL correction")
            return False

        return False

    async def run(self) -> ValidationResult:
        """Run the full validation pipeline with self-healing retries."""
        logger.info("Starting validation pipeline...")

        # Step 1: Pre-generation checks
        pre_result = self.validate_pre_generation()
        if not pre_result.passed:
            for fix in pre_result.fixes:
                self._apply_fix(fix)

        # Step 2: Generate the project
        logger.info("Generating project...")
        generate_project(
            collection=self.collection,
            runtime=self.runtime,
            output_dir=self.output_dir,
        )

        # Step 3: Post-generation tests with retries
        final_all_issues = list(pre_result.issues)
        final_all_fixes = list(pre_result.fixes)

        for attempt in range(self.max_retries):
            logger.info(
                "Validation attempt %d/%d", attempt + 1, self.max_retries
            )

            post_result = await self.validate_post_generation()

            if post_result.passed:
                logger.info("All validation checks passed!")
                return ValidationResult(
                    passed=True,
                    issues=final_all_issues,
                    fixes=final_all_fixes,
                )

            # Collect issues
            final_all_issues.extend(post_result.issues)

            # Try to apply fixes
            fixes_applied = False
            for fix in post_result.fixes:
                if self._apply_fix(fix):
                    final_all_fixes.append(fix)
                    fixes_applied = True

            if not fixes_applied:
                logger.warning("No auto-fix available, stopping retries")
                break

            # Regenerate with updated config
            logger.info("Re-generating with fixes applied...")
            generate_project(
                collection=self.collection,
                runtime=self.runtime,
                output_dir=self.output_dir,
            )

        return ValidationResult(
            passed=False,
            issues=final_all_issues,
            fixes=final_all_fixes,
        )


def run_validation(
    collection: PostmanCollectionData,
    runtime: RuntimeConfig,
    output_dir: str | Path = "./generated_project",
) -> dict:
    """Synchronous entry point for the validation agent."""
    agent = ValidationAgent(collection, runtime, output_dir)
    result = asyncio.run(agent.run())
    return {
        "passed": result.passed,
        "issues": result.issues,
        "fixes": result.fixes,
    }
