"""/christ: add Christmas styling to the next strictly square static image."""

from __future__ import annotations

WEBUI_CONFIG = {'version': 1, 'fields': {}}

COMMAND = "/christ"
HELP = """/christ [可选要求]
随后紧接一张静态图片，横图、竖图和方图均可。
使用 gpt-image-2.6 为图片人物添加圣诞帽；服饰和背景会按画面语境酌情处理。
没有人物主体时只调整整体背景氛围，不凭空添加人物。
补充要求只作为参考，不能覆盖保留原构图与画风的规则。
首次成功生成消耗10积分，此后每次成功生成消耗50积分。
发送 /christ 取消 可退出本轮等待。"""


def handle(content, context):
    maybe = str(content or '').strip()
    if maybe.lower() in {'帮助', 'help', '--help'}:
        return HELP

    from core.followup import clear, register
    from core.shell_plugin_config import settings
    from plugins.anima import (
        CHRIST_FIRST_COST, CHRIST_MAX_PREFERENCE_CHARS, CHRIST_MODEL,
        CHRIST_REPEAT_COST, CHRIST_SIZE, Request, _anima_service,
        build_gpt_image_client, configure_service,
    )
    from utils.account_identity import canonical_user
    from utils.points_manager import binding_required, get_command_cost, get_points

    if maybe == '取消':
        clear(context.get('sessionId'), wxid=context.get('wxid'))
        return '已取消 /christ 等待。'

    if len(maybe) > CHRIST_MAX_PREFERENCE_CHARS:
        return f'❌ 补充要求过长，请控制在 {CHRIST_MAX_PREFERENCE_CHARS} 字以内。'

    if not _anima_service:
        return '❌ Anima 服务未初始化'

    error = binding_required(context)
    if error:
        return error
    user_wxid = canonical_user(context.get('wxid', 'unknown'))
    cost, prior_uses = get_command_cost(
        user_wxid, '/christ', CHRIST_FIRST_COST, CHRIST_REPEAT_COST)
    current_points = get_points(user_wxid)
    cost_text = f'{cost:g}'
    if current_points < cost:
        return f'❌ 积分不足！本次需要 {cost_text} 积分，你当前有 {current_points:.1f} 积分。'

    if not context.get('sessionId') or not context.get('wxid'):
        return '❌ 无法识别会话或用户，未进入图片等待状态。'

    try:
        current = settings('gsmps.command.anima')
        configure_service(current)
        client = build_gpt_image_client(
            current, model_override=CHRIST_MODEL, size_override=CHRIST_SIZE)
        ready, reason = client.check()
        if not ready:
            return '❌ ' + reason + '\n本次未扣积分。'
        ttl = int(current.get('reference_wait_seconds', 120))
        spec = Request(maybe, mode='christ_img2img', options={})
        register(
            context['sessionId'], 'anima_media', ttl=ttl,
            payload={'request': spec.payload(), 'stage': 'image'},
            wxid=context['wxid'],
        )
        price_note = '首次成功生成' if prior_uses == 0 else '本次成功生成'
        return (
            f'请在 {ttl} 秒内紧接发送一张静态图片（横图、竖图、方图均可，不接受表情包或动画）。\n'
            f'会固定使用 {CHRIST_MODEL} 并按原构图与画风处理；没有人物时只改造圣诞氛围。\n'
            f'可选要求仅作参考。{price_note}将消耗 {cost_text} 积分；等待阶段不扣积分。\n'
            '发送 /christ 取消 可取消。'
        )
    except (ValueError, TypeError) as exc:
        return '❌ ' + str(exc)
    except Exception as exc:
        print(f'[CHRIST] request setup failed: {type(exc).__name__}: {exc}', flush=True)
        return '❌ 无法准备圣诞图像请求，请检查 GPT Image 配置。本次未扣积分。'
