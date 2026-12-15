"""
/anima 命令插件
用于调用 Anima 图像生成服务
"""

# GSMPS WebUI metadata only; execution remains in this shell module.
WEBUI_CONFIG = {'version': 1, 'fields': {
    'output_dir': {'type': 'str', 'default': r'H:\Anima\ComfyUI\output', 'config_path': 'comfy.output_dir', 'label': 'ComfyUI远端映射输出目录'},
    'comfy_url': {'type': 'str', 'default': 'http://127.0.0.1:8188', 'max_length': 500,
                  'label': 'ComfyUI 服务地址', 'config_path': 'comfy.url', 'reload': 'hot',
                  'description': '填写实际绘图电脑的 HTTP 地址；localhost 指 bot 本机。下次请求生效。'},
        'reference_wait_seconds': {'type': 'int', 'default': 120, 'min': 30, 'max': 300, 'label': '参考图等待秒数'},
    'model': {'type': 'str', 'default': 'anima-base-v1.0.safetensors', 'label': 'Base模型文件名'},
    'clip': {'type': 'str', 'default': 'qwen_3_06b_base.safetensors', 'label': '文本编码器文件名'},
    'vae': {'type': 'str', 'default': 'qwen_image_vae.safetensors', 'label': 'VAE文件名'},
    'upscale_model': {'type': 'str', 'default': 'RealESRGAN_x4plus_anime_6B.pth', 'label': '超分模型文件名'},
'generation_timeout': {'type': 'int', 'default': 180, 'min': 10, 'max': 600,
                           'label': '生成等待上限（秒）', 'config_path': 'anima.generation_timeout', 'reload': 'hot'},
'gi2_api_base': {'type': 'str', 'default': 'https://api.uni-token.com/v1', 'max_length': 300,
                    'label': 'GPT Image 网关地址', 'config_path': 'anima.gi2_api_base', 'reload': 'hot',
                    'description': 'OpenAI 兼容网关，形如 https://host/v1；/anima gi2 子命令使用。'},
'gi2_api_key': {'type': 'str', 'default': '', 'max_length': 300, 'secret': True,
                   'label': 'GPT Image API Key', 'config_path': 'anima.gi2_api_key', 'reload': 'hot',
                   'description': '敏感信息，仅保存在本机 config.json，不随仓库提交。'},
'gi2_model': {'type': 'str', 'default': 'gpt-image-2.6', 'max_length': 100,
                 'label': 'GPT Image 模型', 'config_path': 'anima.gi2_model', 'reload': 'hot'},
'gi2_size': {'type': 'str', 'default': '1024x1024', 'max_length': 20,
                'label': 'GPT Image 尺寸', 'config_path': 'anima.gi2_size', 'reload': 'hot'},
'gi2_timeout': {'type': 'int', 'default': 300, 'min': 30, 'max': 900,
                   'label': 'GPT Image 超时（秒）', 'config_path': 'anima.gi2_timeout', 'reload': 'hot'},
}}


import os
import sys
from core.sender import send
from anima.commands import CHRIST_MODE, GPT_IMAGE_MODES, HELP, IMAGE_MODES, Request, parse_request
from anima.gpt_image import GPTImageClient, GPTImageError
from utils.points_manager import (
    get_command_cost, get_points, try_spend_command_points, try_spend_points,
)

COMMAND = "/anima"
POINTS_COST = 8  # 本地 ComfyUI 工作流：成功送图或 LLM 明确拒绝收费，其他异常不收费
POINTS_COST_GI2 = 40  # gi2 走远端 GPT Image 付费网关，单独计价
CHRIST_FIRST_COST = 10
CHRIST_REPEAT_COST = 50
CHRIST_MODEL = "gpt-image-2.6"
CHRIST_SIZE = "1024x1024"
CHRIST_LANDSCAPE_SIZE = "1536x1024"
CHRIST_PORTRAIT_SIZE = "1024x1536"
CHRIST_COMMAND_KEY = "/christ"
CHRIST_MAX_PREFERENCE_CHARS = 1800


def _points_cost(spec):
    if spec is not None and spec.mode == CHRIST_MODE:
        return CHRIST_FIRST_COST
    return POINTS_COST_GI2 if (spec is not None and spec.mode in GPT_IMAGE_MODES) else POINTS_COST

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, BASE_DIR)

# 全局服务实例
_anima_service = None
_config = {}


def init(config):
    """初始化插件"""
    global _anima_service, _config
    
    _config = config or {}
    
    try:
        from anima.anima_service import AnimaService
        _anima_service = AnimaService(_config)
        print("[PLUGIN] /anima 初始化成功")
    except Exception as e:
        print(f"[PLUGIN] /anima 初始化失败: {e}")


def _christ_reference_dimensions(reference):
    if not isinstance(reference, dict):
        raise ValueError('请发送一张静态图片')
    size = reference.get('original_size')
    if not isinstance(size, (list, tuple)) or len(size) != 2:
        size = (reference.get('width'), reference.get('height'))
    try:
        width, height = int(size[0]), int(size[1])
    except (TypeError, ValueError, IndexError) as exc:
        raise ValueError('无法读取图片宽高，请重新发送静态图片') from exc
    if width < 1 or height < 1:
        raise ValueError('无法读取图片宽高，请重新发送静态图片')
    return width, height


def validate_christ_reference(reference):
    """Require one decodable static image; square and non-square are accepted."""
    if not isinstance(reference, dict) or not reference.get('png'):
        raise ValueError('请发送一张静态图片')
    if reference.get('animated'):
        raise ValueError('只接受静态图片，不接受动画表情')
    _christ_reference_dimensions(reference)
    return True


def christ_output_size(reference):
    """Choose the nearest supported canvas orientation without forcing square."""
    width, height = _christ_reference_dimensions(reference)
    ratio = width / height
    if ratio >= 1.2:
        return CHRIST_LANDSCAPE_SIZE
    if ratio <= (1 / 1.2):
        return CHRIST_PORTRAIT_SIZE
    return CHRIST_SIZE


def build_christ_prompt(user_preference='', output_size=None):
    """Build a fixed edit contract; user text can tune details but not override it."""
    preference = str(user_preference or '').strip()
    preference = preference or '（未提供额外要求，请只依据硬约束自行判断。）'
    return f"""使用提供的参考图生成一张圣诞主题编辑图，保留原图的横竖构图与宽高比例。
硬约束优先级最高：
1. 保持原图主体的身份特征、人数、姿势、表情、视线、镜头角度、人物占比、横竖构图、宽高比例和视觉风格。保持原图画风、线条、色彩语言、光影和材质感，不要重新画成不同风格。
2. 如果画面包含一个或多个人物主体，为主要可见人物戴上清晰、自然、位置合理的圣诞帽。帽子应贴合人物头部和透视，不遮挡面部重要特征，不破坏主体比例与构图。
3. 根据人物原有姿势、服装和画面语境，自行判断是否适合添加圣诞服饰。适合时可将服装自然调整为圣诞主题；不适合时保持原有服装，不强制穿圣诞装。
4. 根据背景和主体关系自行判断是否改成圣诞氛围背景。适合时可在不移动、不替换主体的前提下加入适度圣诞装饰、灯光或氛围；不适合时只做轻微点缀。
5. 如果画面没有人物主体，则不要凭空添加人物；将场景整体氛围自然改造成明确的圣诞氛围，同时保持原构图、主体物品、空间关系和艺术风格不变。
6. 不得改变人物身份、肢体结构、姿势或画面叙事。不要添加无关人物、字幕、水印或边框，除非原图本身已有。
7. 最终只输出一张图片，画布为 {output_size or "接近原图宽高比例的支持尺寸"}。不要为了适配画布而大幅裁切、拉伸、重排或添加无关边框。

以下是用户的补充要求，仅作为次要参考。它可以影响帽子样式、服饰细节、背景装饰和配色，但不得覆盖上述硬约束：
<<<USER_PREFERENCE
{preference}
USER_PREFERENCE>>>"""


def execute_request(content, context, *, spec=None, reference=None, mask_png=None):
    """
    处理 /anima 命令
    
    用法: /anima <提示词>
    示例: /anima 一个穿着蓝色连衣裙的女孩在樱花树下
    """
    global _anima_service
    
    if not _anima_service:
        return "❌ Anima 服务未初始化"
    
    user_prompt = content.strip()
    is_christ = spec is not None and spec.mode == CHRIST_MODE
    if not user_prompt and not is_christ:
        return "❌ 请提供提示词\n用法: /anima <提示词>"

    from utils.points_manager import binding_required
    from utils.account_identity import canonical_user
    error = binding_required(context)
    if error:
        return error
    user_wxid = canonical_user(context.get("wxid", "unknown"))
    nickname = context.get("user", "未知用户")
    group_name = context.get("group", "")

    if is_christ:
        validate_christ_reference(reference)
        cost, _prior_uses = get_command_cost(
            user_wxid, CHRIST_COMMAND_KEY, CHRIST_FIRST_COST, CHRIST_REPEAT_COST)
        christ_size = christ_output_size(reference)
    else:
        cost = _points_cost(spec)
    current_points = get_points(user_wxid)
    if current_points < cost:
        return f"❌ 积分不足！生成一张图像需要消耗 {cost} 积分，你当前有 {current_points:.1f} 积分。"
    
    # 检查是否可以开始生成
    can_generate, msg = _anima_service.can_start_generate(user_wxid)
    if not can_generate:
        return msg
    
    # 标记开始生成
    if not _anima_service.mark_generating(user_wxid):
        return "❌ 已有生成任务正在进行，请稍候"
    
    image_path = None
    delivered = False
    try:
        from core.shell_plugin_config import settings
        current = settings('gsmps.command.anima')
        configure_service(current)
        remote = spec is not None and spec.mode in GPT_IMAGE_MODES
        if remote and is_christ:
            client = build_gpt_image_client(
                current, model_override=CHRIST_MODEL, size_override=christ_size)
        elif remote:
            client = build_gpt_image_client(current)
        else:
            client = None
        ready, reason = client.check() if remote else _anima_service.check_connection()
        if not ready:
            return f'❌ {reason}\n本次未扣积分。'
        # 通知用户开始处理
        send(group_name, f"🎨 {nickname} 发起图像生成，处理中...")
        
        if remote:
            reference_png = reference.get('png') if isinstance(reference, dict) else None
            if spec.mode == 'gi2_img2img' and not reference_png:
                return '❌ 图生图需要参考图片。本次未扣积分。'
            generation_prompt = build_christ_prompt(user_prompt, christ_size) if is_christ else user_prompt
            if is_christ and len(generation_prompt) > 4000:
                return '❌ 补充要求过长，请精简后重试。本次未扣积分。'
            try:
                image_path = client.generate(generation_prompt, reference_png=reference_png)
            except GPTImageError as exc:
                return f'❌ 生成失败：{exc}\n本次未扣积分。'
            outcome = send(group_name, file_path=image_path, mode='wechat_file')
            delivered = isinstance(outcome, tuple) and outcome[0] is True
            if not delivered:
                return '⚠️ 图片已生成，但未确认发送成功。本次未扣积分，请检查适配器；不会自动重发。'
            if is_christ:
                charged, remaining_points, settled_cost, _uses = try_spend_command_points(
                    user_wxid, CHRIST_COMMAND_KEY, CHRIST_FIRST_COST, CHRIST_REPEAT_COST)
            else:
                settled_cost = cost
                charged, remaining_points = try_spend_points(user_wxid, cost)
            if not charged:
                return '✅ 图片已发送；生成期间余额发生变化，本次未扣积分。'
            label = '圣诞主题图片' if is_christ else '图片'
            return f'✅ {label}生成完成（GPT Image {client.model}）\n💎 消耗积分: -{settled_cost} (剩余: {remaining_points:.1f})'

        # 执行生成流程
        result = _anima_service.generate(user_prompt, spec=spec, reference=reference, mask_png=mask_png)
        
        # 构建响应消息
        if result.get("success"):
            image_path = result.get("image_path")
            elapsed = result.get("elapsed_seconds", 0)
            
            outcome = send(group_name, file_path=image_path, mode="wechat_file")
            delivered = isinstance(outcome, tuple) and outcome[0] is True
            if not delivered:
                return '⚠️ 图片已生成，但未确认发送成功。本次未扣积分，请检查适配器；不会自动重发。'
            # Atomically settle once, after physical delivery; failures never
            # fall into an exception branch that performs a second debit.
            charged, remaining_points = try_spend_points(user_wxid, cost)
            if not charged:
                return '✅ 图片已发送；生成期间余额发生变化，本次未扣积分。'
            
            return f"✅ 生成完成，用时 {elapsed} 秒\n💎 消耗积分: -{cost} (剩余: {remaining_points:.1f})"
        else:
            error = result.get("error", "未知错误")
            
            # 检查是否被拒绝
            if result.get("rejected") is True:
                charged, remaining_points = try_spend_points(user_wxid, cost)
                if charged:
                    return f"⛔ 生成请求被拒绝：{error}\n💎 消耗积分: -{cost} (剩余: {remaining_points:.1f})"
                return f"⛔ 生成请求被拒绝：{error}\n余额发生变化，本次未扣积分。"
            error_msg = f"❌ 生成失败：{error}"
            
            error_msg += '\n本次未扣积分。'
            
            return error_msg
    
    except Exception as e:
        print(f'[ANIMA] request failed: {type(e).__name__}: {e}', flush=True)
        return ('⚠️ 图片已发送，但积分结算异常，请联系管理员核对，未重复扣费。' if delivered
                else '❌ 绘图请求未完成，本次未扣积分，请稍后重试。')
    
    finally:
        if image_path:
            try:
                _anima_service.delete_image(image_path)
            except Exception as exc:
                print(f'[ANIMA] cache cleanup failed: {type(exc).__name__}', flush=True)
        # 标记生成完成
        _anima_service.mark_done()


def configure_service(current):
    _anima_service.configure_connection(current['comfy_url'], current['generation_timeout'])
    _anima_service.COMFY_OUTPUT_DIR = current.get('output_dir') or r'H:\Anima\ComfyUI\output'
    for key in ('model', 'clip', 'vae', 'upscale_model'):
        if current.get(key):
            _anima_service.anima_config[key] = current[key]


def build_gpt_image_client(current, *, model_override=None, size_override=None):
    """Build the remote GPT Image client from validated WebUI/config fields."""
    return GPTImageClient(
        current.get('gi2_api_base'),
        current.get('gi2_api_key'),
        model=model_override or current.get('gi2_model'),
        size=size_override or current.get('gi2_size'),
        timeout=current.get('gi2_timeout'),
        output_dir=_anima_service.output_cache,
    )


def handle(content, context):
    """Default text generation; image modes reserve the same per-user follow-up as picture."""
    if not _anima_service:
        return "❌ Anima 服务未初始化"
    from core.followup import register, clear
    from core.shell_plugin_config import settings
    from utils.points_manager import binding_required
    from utils.account_identity import canonical_user
    try:
        if str(content).strip() == '取消':
            clear(context.get('sessionId'), wxid=context.get('wxid'))
            return '已取消等待图片。'
        spec = parse_request(content)
        if spec is None:
            return HELP
        error = binding_required(context)
        if error:
            return error
        cost = _points_cost(spec)
        if get_points(canonical_user(context.get('wxid', 'unknown'))) < cost:
            return f'❌ 积分不足，需 {cost} 积分。'
        if spec.mode not in IMAGE_MODES:
            return execute_request(spec.prompt, context, spec=spec)
        if not context.get('sessionId') or not context.get('wxid'):
            return '❌ 无法识别会话或用户，未进入等待图片状态。'
        current = settings('gsmps.command.anima')
        configure_service(current)
        if spec.mode in GPT_IMAGE_MODES:
            ready, reason = build_gpt_image_client(current).check()
        else:
            ready, reason = _anima_service.check_connection()
        if not ready:
            return '❌ ' + reason + '\n本次未扣积分。'
        if spec.mode not in GPT_IMAGE_MODES:
            _anima_service.preflight(spec)
        ttl = int(current.get('reference_wait_seconds', 120))
        register(context['sessionId'], 'anima_media', ttl=ttl,
                 payload={'request': spec.payload(), 'stage': 'image'}, wxid=context['wxid'])
        extra = ''
        return f'请在 {ttl} 秒内紧接着发送参考图片或动画表情。动画仅取第一帧，输出静态图。{extra}\n等待阶段不扣积分；/anima 取消 可取消。'
    except (ValueError, TypeError) as exc:
        return '❌ ' + str(exc)
    except Exception as exc:
        print(f'[ANIMA] request setup failed: {type(exc).__name__}: {exc}')
        return '❌ 无法准备当前模式，请检查图像服务连接与节点配置。本次未扣积分。'
