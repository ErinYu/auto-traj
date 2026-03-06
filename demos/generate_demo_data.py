#!/usr/bin/env python3
"""
Demo Data Set Generator

Generate sample trajectories to demonstrate the AutoTraj platform.

This script creates:
- 100+ sample trajectories in ATIF v1.6 format
- Various agent tasks (math, coding, reasoning)
- Different outcomes (success, failure, timeout)
- Export to JSON files

Usage:
    python demos/generate_demo_data.py --count 100 --output demos/data/
"""

import argparse
import json
import random
from datetime import datetime, timedelta
from pathlib import Path
from typing import List

# Add src to path for imports
import sys
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from auto_traj.trajectory.schemas.atif_v16 import (
    ATIFTrajectory,
    TrajectoryStep,
    StepStatus,
    ActionType,
    ObservationType,
)


class DemoTrajectoryGenerator:
    """Generate sample trajectories for demo purposes."""

    # Sample task templates
    TASK_TEMPLATES = [
        {
            "task": "Solve 2+2",
            "description": "Simple arithmetic calculation",
            "steps": [
                {"action": "thought", "content": "I need to calculate 2+2", "observation": "Processing"},
                {"action": "tool_use", "content": "calculator", "observation": "4"},
            ],
            "success": True,
        },
        {
            "task": "Reverse string 'hello'",
            "description": "String manipulation task",
            "steps": [
                {"action": "thought", "content": "Need to reverse the string", "observation": "Planning"},
                {"action": "tool_use", "content": "string_reverse", "observation": "olleh"},
            ],
            "success": True,
        },
        {
            "task": "Sort list [3,1,2]",
            "description": "List sorting task",
            "steps": [
                {"action": "thought", "content": "I need to sort this list", "observation": "Analyzing"},
                {"action": "tool_use", "content": "sort", "observation": "[1, 2, 3]"},
            ],
            "success": True,
        },
        {
            "task": "Calculate fibonacci(10)",
            "description": "Fibonacci sequence calculation",
            "steps": [
                {"action": "thought", "content": "I need to compute fibonacci", "observation": "Planning"},
                {"action": "tool_use", "content": "fibonacci", "observation": "55"},
            ],
            "success": True,
        },
        {
            "task": "Parse JSON data",
            "description": "JSON parsing task (may fail)",
            "steps": [
                {"action": "thought", "content": "I need to parse the JSON", "observation": "Planning"},
                {"action": "tool_use", "content": "json_parse", "observation": "Error: Invalid JSON"},
            ],
            "success": False,
        },
        {
            "task": "Infinite loop simulation",
            "description": "Timeout simulation",
            "steps": [
                {"action": "thought", "content": "Starting computation", "observation": "Running"},
                {"action": "tool_use", "content": "compute", "observation": "Timeout"},
            ],
            "success": False,
        },
        {
            "task": "Find prime factors",
            "description": "Prime factorization",
            "steps": [
                {"action": "thought", "content": "I need to find prime factors", "observation": "Analyzing"},
                {"action": "tool_use", "content": "factorize", "observation": "[2, 5, 7]"},
            ],
            "success": True,
        },
    ]

    def __init__(self, agent_framework: str = "langchain"):
        self.agent_framework = agent_framework
        self.trajectory_count = 0

    def generate_trajectory(
        self,
        task_index: int,
        agent_id: str,
        success_rate: float = 0.8,  # 80% success rate
    ) -> ATIFTrajectory:
        """Generate a single trajectory based on task template."""
        template = self.TASK_TEMPLATES[task_index % len(self.TASK_TEMPLATES)]

        # Determine if this trajectory succeeds or fails
        succeeds = random.random() < success_rate

        trajectory = ATIFTrajectory(
            trajectory_id=f"demo-{self.trajectory_count:06d}",
            agent_id=agent_id,
            agent_framework=self.agent_framework,
            task_description=template["task"],
            environment_type="code-execution",
            start_time=datetime.utcnow() - timedelta(
                seconds=random.randint(10, 300)  # Random duration
            ),
        )

        # Add steps
        for step_data in template["steps"]:
            # Determine status based on success and error types
            if not succeeds:
                if "Error" in step_data["observation"]:
                    status = StepStatus.FAILED
                else:
                    status = StepStatus.TIMEOUT
            elif template["success"]:
                status = StepStatus.COMPLETED
            else:
                status = StepStatus.FAILED

            # Map action type
            action_map = {
                "thought": ActionType.THOUGHT,
                "tool_use": ActionType.TOOL_USE,
                "code_execution": ActionType.CODE_EXECUTION,
                "api_call": ActionType.API_CALL,
            }
            action_type = action_map.get(
                step_data["action"],
                ActionType.TOOL_USE,
            )

            # Map observation type
            obs_map = {
                "result": ObservationType.RESULT,
                "error": ObservationType.ERROR,
                "intermediate": ObservationType.INTERMEDIATE,
            }
            obs_type = obs_map.get(
                step_data["observation"],
                ObservationType.RESULT,
            )

            step = TrajectoryStep(
                step_id=len(trajectory.steps) + 1,
                timestamp=datetime.utcnow() - timedelta(
                    seconds=random.randint(1, 60)
                ),
                status=status,
                action_type=action_type.value,
                action_content=step_data["content"],
                observation_type=obs_type.value,
                observation_content=step_data["observation"],
                token_count=random.randint(50, 500),
                cost_usd=random.uniform(0.0001, 0.01),
                duration_ms=random.randint(100, 5000),
            )

            trajectory.add_step(step)

        # Set final status
        final_status = StepStatus.COMPLETED if succeeds else (
            StepStatus.FAILED if "Timeout" not in template["task"] else StepStatus.TIMEOUT
        )
        trajectory.finalize(status=final_status)

        self.trajectory_count += 1
        return trajectory

    def generate_batch(
        self,
        count: int,
        agent_id: str = "demo-agent",
        success_rate: float = 0.8,
    ) -> List[ATIFTrajectory]:
        """Generate a batch of trajectories."""
        return [
            self.generate_trajectory(
                task_index=random.randint(0, len(self.TASK_TEMPLATES) - 1),
                agent_id=agent_id,
                success_rate=success_rate,
            )
            for _ in range(count)
        ]

    def export_to_json(
        self,
        trajectories: List[ATIFTrajectory],
        output_dir: Path,
        batch_size: int = 100,
    ) -> None:
        """Export trajectories to JSON files."""
        output_dir.mkdir(parents=True, exist_ok=True)

        # Split into batches
        for i in range(0, len(trajectories), batch_size):
            batch = trajectories[i:i + batch_size]
            batch_file = output_dir / f"batch_{i // batch_size:04d}.json"

            # Convert to dict for JSON serialization
            trajectory_dicts = [
                t.model_dump(mode="json")
                for t in batch
            ]

            with open(batch_file, "w") as f:
                json.dump(trajectory_dicts, f, indent=2, default=str)

            print(f"Exported {len(batch)} trajectories to {batch_file.name}")

        # Also export summary statistics
        summary_file = output_dir / "summary.json"
        summary = {
            "total_trajectories": len(trajectories),
            "agent_framework": self.agent_framework,
            "generation_date": datetime.utcnow().isoformat(),
            "task_types": len(self.TASK_TEMPLATES),
            "files": [f.name for f in output_dir.glob("*.json") if f.is_file()],
        }

        with open(summary_file, "w") as f:
            json.dump(summary, f, indent=2, default=str)


def main():
    parser = argparse.ArgumentParser(
        description="Generate demo trajectory data set"
    )
    parser.add_argument(
        "--count",
        type=int,
        default=100,
        help="Number of trajectories to generate (default: 100)",
    )
    parser.add_argument(
        "--output",
        type=str,
        default="demos/data",
        help="Output directory for generated data (default: demos/data/)",
    )
    parser.add_argument(
        "--agent-framework",
        type=str,
        default="langchain",
        choices=["langchain", "autogen", "crewai", "openai", "metagpt"],
        help="Agent framework for trajectories (default: langchain)",
    )
    parser.add_argument(
        "--success-rate",
        type=float,
        default=0.8,
        help="Success rate for tasks 0.0-1.0 (default: 0.8)",
    )

    args = parser.parse_args()

    print(f"Generating {args.count} demo trajectories...")
    print(f"Agent framework: {args.agent_framework}")
    print(f"Success rate: {args.success_rate * 100}%")

    # Generate trajectories
    generator = DemoTrajectoryGenerator(agent_framework=args.agent_framework)
    trajectories = generator.generate_batch(
        count=args.count,
        agent_id="demo-agent-1",
        success_rate=args.success_rate,
    )

    # Export to JSON
    output_path = Path(args.output)
    generator.export_to_json(trajectories, output_path)

    # Print summary
    success_count = sum(
        1 for t in trajectories
        if t.status == StepStatus.COMPLETED
    )
    fail_count = sum(
        1 for t in trajectories
        if t.status in (StepStatus.FAILED, StepStatus.TIMEOUT)
    )

    print(f"\nGeneration complete!")
    print(f"Total trajectories: {len(trajectories)}")
    print(f"Successful: {success_count}")
    print(f"Failed: {fail_count}")
    print(f"Output directory: {output_path.absolute()}")

    # Calculate statistics
    total_tokens = sum(t.total_tokens for t in trajectories)
    total_cost = sum(t.total_cost_usd for t in trajectories)
    avg_steps = sum(len(t.steps) for t in trajectories) / len(trajectories)

    print(f"\nStatistics:")
    print(f"  Total tokens: {total_tokens:,}")
    print(f"  Total cost: ${total_cost:.4f}")
    print(f"  Avg steps per trajectory: {avg_steps:.1f}")


if __name__ == "__main__":
    main()
