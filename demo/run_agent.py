#!/usr/bin/env python3
"""Main entry point for running the Solana DeFi Price Prediction Agent."""
import argparse
import sys
from pathlib import Path

# Add src to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from src.agent.orchestrator import AgentOrchestrator
from src.utils.config import load_config


def main():
    """Run the price prediction agent."""
    parser = argparse.ArgumentParser(
        description="Solana DeFi Price Prediction Agent",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Run 3 cycles with 30 second intervals
  python run_agent.py --cycles 3 --interval 30

  # Run indefinitely with default settings
  python run_agent.py

  # Run in quiet mode
  python run_agent.py --cycles 5 --quiet
        """,
    )

    parser.add_argument(
        "--cycles",
        type=int,
        default=3,
        help="Number of cycles to run (default: 3, use 0 for indefinite)",
    )
    parser.add_argument(
        "--interval",
        type=int,
        default=None,
        help="Seconds between cycles (default: from config, typically 60)",
    )
    parser.add_argument(
        "--config",
        type=str,
        default=None,
        help="Path to config.yaml file",
    )
    parser.add_argument(
        "--skip-historical",
        action="store_true",
        help="Skip fetching historical data on startup",
    )
    parser.add_argument(
        "--quiet",
        action="store_true",
        help="Reduce output verbosity",
    )

    args = parser.parse_args()

    # Load configuration
    print("Loading configuration...")
    config = load_config(args.config)

    # Check for API key
    if not config.grok_api_key:
        print("\n⚠️  Warning: GROK_API_KEY not found in environment.")
        print("   LLM reasoning will use fallback rule-based decisions.")
        print("   Set GROK_API_KEY in .env file for full functionality.\n")

    # Create orchestrator
    print("Creating agent orchestrator...")
    agent = AgentOrchestrator(config=config)

    # Initialize
    print("\n" + "="*60)
    print("INITIALIZING AGENT")
    print("="*60)

    try:
        agent.initialize(fetch_historical=not args.skip_historical)
    except Exception as e:
        print(f"Warning during initialization: {e}")
        print("Continuing with partial initialization...")

    # Show status
    status = agent.get_status()
    print(f"\nAgent Status:")
    print(f"  Buffer size: {status['buffer_size']} points")
    print(f"  Buffer ready: {status['buffer_ready']}")
    print(f"  Grok LLM available: {status['grok_available']}")
    print(f"  Log file: {status['log_file']}")

    # Run agent loop
    num_cycles = args.cycles if args.cycles > 0 else None

    print("\n" + "="*60)
    print("STARTING AGENT LOOP")
    print("="*60)

    if num_cycles:
        print(f"Running {num_cycles} cycles...")
    else:
        print("Running indefinitely (Ctrl+C to stop)...")

    try:
        logs = agent.run_loop(
            num_cycles=num_cycles,
            interval=args.interval,
            verbose=not args.quiet,
        )

        # Export summary
        print("\n" + "="*60)
        print("SESSION COMPLETE")
        print("="*60)

        summary_path = agent.logger.export_summary()
        print(f"\nSession summary exported to: {summary_path}")
        print(f"Full logs available at: {agent.logger.log_file}")

        # Print quick summary
        actions = {"BUY": 0, "SELL": 0, "HOLD": 0, "BLOCKED": 0}
        for log in logs:
            action = log.simulation.get("action", "HOLD")
            actions[action] = actions.get(action, 0) + 1

        print(f"\nAction Summary:")
        for action, count in actions.items():
            if count > 0:
                print(f"  {action}: {count}")

    except KeyboardInterrupt:
        print("\n\nInterrupted by user. Stopping agent...")
        agent.stop()

        # Still export summary
        summary_path = agent.logger.export_summary()
        print(f"\nPartial session summary exported to: {summary_path}")


if __name__ == "__main__":
    main()
