# -*- coding: utf-8 -*-
"""大模型通道客户端。

通过环境变量读取配置：
  LLM_API_KEY   密钥，留空表示未配置（调用方应降级到规则通道）
  LLM_BASE_URL  接口地址，默认 https://api.openai.com/v1
  LLM_MODEL     模型名，默认 gpt-4o-mini

调用失败（未配置、超时、非 200、非法 JSON）时抛出 LlmUnavailable，
由 cascade 捕获后走规则降级，不在本模块内吞掉异常。
"""
from __future__ import annotations

import json
import os

import httpx

LLM_BASE_URL = os.getenv('LLM_BASE_URL', 'https://api.openai.com/v1')
LLM_MODEL = os.getenv('LLM_MODEL', 'gpt-4o-mini')
LLM_API_KEY = os.getenv('LLM_API_KEY', '')
TIMEOUT_SECONDS = 5.0
MAX_RETRY = 1

SYSTEM_PROMPT = '你是中文社交媒体情感分析员。阅读微博正文，判断情感极性。'
USER_TEMPLATE = (
    '判断下面这条微博正文的情感极性。只输出 JSON，不要多余文字：'
    '{{"label":"POS|NEU|NEG","score":-1到1之间的数字,'
    '"reason":不超过50字的中文判断依据}}。正文：{text}'
)


class LlmUnavailable(Exception):
    """大模型不可用或返回非法结果，调用方应降级到规则通道。"""


def is_configured() -> bool:
    return bool(LLM_API_KEY)


async def judge(text: str) -> dict:
    """调用大模型判定单条文本。

    返回：{'label': POS/NEU/NEG, 'score': float, 'reason': str}
    抛出 LlmUnavailable：未配置、网络失败、超时或 JSON 非法。
    """
    if not is_configured():
        raise LlmUnavailable('LLM_API_KEY 未配置')

    payload = {
        'model': LLM_MODEL,
        'messages': [
            {'role': 'system', 'content': SYSTEM_PROMPT},
            {'role': 'user', 'content': USER_TEMPLATE.format(text=text)},
        ],
        'temperature': 0.0,
        'response_format': {'type': 'json_object'},
    }
    headers = {'Authorization': f'Bearer {LLM_API_KEY}'}

    last_err: Exception | None = None
    for attempt in range(MAX_RETRY + 1):
        try:
            async with httpx.AsyncClient(timeout=TIMEOUT_SECONDS) as client:
                resp = await client.post(
                    f'{LLM_BASE_URL.rstrip("/")}/chat/completions',
                    json=payload,
                    headers=headers,
                )
            if resp.status_code != 200:
                raise LlmUnavailable(f'LLM 返回状态码 {resp.status_code}')
            content = resp.json()['choices'][0]['message']['content']
            data = json.loads(content)
            label = str(data['label']).upper()
            if label not in ('POS', 'NEU', 'NEG'):
                raise LlmUnavailable('LLM 返回非法 label')
            score = float(data.get('score', 0.0))
            score = max(-1.0, min(1.0, score))
            reason = str(data.get('reason', ''))[:255]
            return {'label': label, 'score': round(score, 4), 'reason': reason}
        except (httpx.HTTPError, KeyError, ValueError, LlmUnavailable) as err:
            last_err = err
            continue

    raise LlmUnavailable(f'大模型调用失败：{last_err}')
