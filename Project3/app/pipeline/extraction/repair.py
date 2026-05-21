"""Repair agent — rebuilds extraction prompt after JSON parse failure."""


class RepairAgent:
    async def build_repair_prompt(
        self, original_prompt: str, bad_output: str, error: str
    ) -> str:
        repair_instruction = (
            f"\n\n--- REPAIR INSTRUCTION ---\n"
            f"Your previous response could not be parsed as JSON.\n"
            f"Parse error: {error}\n\n"
            f"Your previous (invalid) output was:\n{bad_output[:500]}\n\n"
            f"Please respond with ONLY valid JSON. No markdown, no code blocks, no prose.\n"
            f"Start your response with '{{' and end with '}}'. Nothing else.\n"
            f"--- END REPAIR INSTRUCTION ---\n"
        )
        return original_prompt + repair_instruction
