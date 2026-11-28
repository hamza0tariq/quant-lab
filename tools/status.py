"""
tools.status
Displays live cluster status, queue depths, engine state, and AI accounts pool.
"""

import sys
from pathlib import Path

LAB_ROOT = Path(__file__).parent.parent.resolve()
if str(LAB_ROOT) not in sys.path:
    sys.path.insert(0, str(LAB_ROOT))

from common.queue_manager import QueueManager
from common.strategy_id_manager import peek_current_strategy_id
from common.cluster_state import ClusterStateManager
from ai_engine.account_manager import MultiAccountAIManager

def print_status():
    qm = QueueManager()
    cs = ClusterStateManager()
    ai = MultiAccountAIManager()

    c_state = cs.get_state()
    state = c_state.get("state", "IDLE")
    keyword = c_state.get("keyword", "IDLE")
    current_task = c_state.get("current_task")

    print(f"Next Strategy ID : {peek_current_strategy_id()}")
    print(f"Engine State     : {state} ({keyword})")
    if current_task:
        print(f"Active Task      : {current_task.get('phase')} on {current_task.get('asset', 'N/A')}")
        print(f"Progress         : {current_task.get('progress_pct', 0)}%")
    else:
        print(f"Active Task      : None (System Idle)")

    depths = qm.get_queue_depth()
    print("\nQueue Depths:")
    for q_name, d in depths.items():
        print(f"  - {q_name:<15}: {d} items")

    rep = ai.get_status_report()
    print(f"\nAI Account Pool  : {rep.get('total_accounts', 0)} Google AI Pro accounts configured")
    active_accs = [a['account_id'] for a in rep.get('accounts', []) if a.get('active')]
    print(f"Active Accounts  : {', '.join(active_accs)}")

if __name__ == "__main__":
    print_status()
