"""Websocket agent that plays one of the policies in sim/policies.py on the real server.

    python3 -m server.server --seed 1
    python3 -m agents.policy_agent --policy scripted
"""

import argparse
import asyncio
import logging
from typing import Any, Dict, Optional

from agents.base_agent import BaseAgent
from sim.policies import POLICIES


class PolicyAgent(BaseAgent):
    def __init__(self, policy, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        self.policy = policy
        self.last_score = 0

    async def deliberate(self) -> Optional[Dict[str, Any]]:
        state = self.current_state
        if not state or state.get("game_over"):
            return None
        if state.get("score") != self.last_score:
            self.last_score = state.get("score")
            logging.info(f"score={state['score']} wave={state['wave']} lives={state['lives']}")
        return self.policy(state)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Agent driven by a policy from sim/policies.py")
    parser.add_argument("--policy", "-p", choices=sorted(POLICIES), default="scripted")
    parser.add_argument("--seed", "-s", type=int, default=None, help="seed of a stochastic policy")
    parser.add_argument("--uri", "-u", type=str, default="ws://localhost:8765/ws", help="Server WebSocket URI")
    args = parser.parse_args()
    policy = POLICIES[args.policy]()
    if hasattr(policy, "reset"):
        policy.reset(args.seed)
    asyncio.run(PolicyAgent(policy, server_uri=args.uri).run())
