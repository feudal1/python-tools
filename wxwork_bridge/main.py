from __future__ import annotations

import argparse
import logging
import sys

from .config import Settings, load_local_env


def doctor(settings: Settings) -> int:
    print("wxwork_bridge 检查")
    print(f"  CorpID: {'已配置' if settings.corpid else '未配置'}")
    print(f"  Secret: {'已配置' if settings.secret else '未配置'}")
    print(f"  客服账号 open_kfid: {settings.open_kfid or '（自动取唯一账号）'}")
    print(f"  客户白名单 external_userid: {settings.external_userid or '（未限制）'}")
    print(f"  陪玩接口: {settings.buddy_url}")
    print(f"  轮询间隔: {settings.poll_interval:.0f}s")
    print(f"  状态文件: {settings.state_file}")
    if settings.corpid and settings.secret:
        try:
            from .wecom import WeCom

            wecom = WeCom(settings.corpid, settings.secret)
            accounts = wecom.kf_accounts()
            print(f"  客服账号列表: {len(accounts)} 个")
            for account in accounts:
                print(f"    - {account.get('name')}: {account.get('open_kfid')}")
        except Exception as exc:
            print(f"  API 连通性: 失败（{exc}）")
            return 2
    return 0 if settings.corpid and settings.secret else 2


def main(argv: list[str] | None = None) -> int:
    load_local_env()
    parser = argparse.ArgumentParser(description="微信客服 → 截屏 → game-buddy 陪玩桥")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("doctor", help="检查配置与 API 连通性")
    sub.add_parser("start", help="启动轮询桥")
    args = parser.parse_args(argv)
    settings = Settings.from_env()
    if args.command == "doctor":
        return doctor(settings)

    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    from .bridge import run

    try:
        run(settings)
    except KeyboardInterrupt:
        return 130
    except Exception as exc:
        print(str(exc), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
