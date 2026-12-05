import argparse
import json

from fintech_session import PaymentEvent, SessionRequest, configured_client, run_session


def main() -> None:
    parser = argparse.ArgumentParser(description="Start a scoped fintech video session")
    parser.add_argument("--account-id", required=True)
    parser.add_argument("--session-id", required=True)
    parser.add_argument("--amount-cents", type=int, default=125000)
    args = parser.parse_args()
    payment = PaymentEvent(args.account_id, args.session_id, args.amount_cents, "USD")
    request = SessionRequest(args.account_id, args.session_id, "reviewer-1", "Privacy reviewer", payment)
    print(json.dumps(run_session(configured_client(), request, __import__("os").environ.get("INFRAI_BUCKET", "fintech-session-artifacts")), indent=2))


if __name__ == "__main__":
    main()
