"""飞书自定义机器人 webhook 发送。

@author jiaolin
"""

from __future__ import annotations

import logging

import httpx

logger = logging.getLogger(__name__)


def send_feishu_text(webhook_url: str, text: str) -> None:
    """向飞书自定义机器人发送 text 消息。

    @param webhook_url: 机器人 webhook URL
    @param text: 消息正文
    """
    if not webhook_url:
        raise ValueError("webhook_url is empty")
    payload = {
        "msg_type": "text",
        "content": {"text": text},
    }
    with httpx.Client(timeout=15.0) as client:
        response = client.post(webhook_url, json=payload)
        response.raise_for_status()
        body = response.json() if response.content else {}
        # 飞书成功通常 StatusCode/code == 0
        code = body.get("StatusCode", body.get("code"))
        if code not in (None, 0, "0"):
            raise RuntimeError(f"feishu webhook error: {body}")
        logger.info("feishu webhook accepted")
