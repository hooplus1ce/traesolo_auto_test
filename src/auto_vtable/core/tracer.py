"""操作全链路追踪模块，自动记录所有浏览器操作日志，并支持失败自动重试"""
from datetime import datetime
from typing import Any, Callable
from loguru import logger
from tenacity import retry, stop_after_attempt, wait_exponential, retry_if_exception_type
from DrissionPage.errors import ElementNotFoundError, WaitTimeoutError, CanNotClickError, JavaScriptError
from auto_vtable.config import settings
def tracked_action(action_name: str, retry_count: int = None) -> Callable:
    """
    统一装饰器：自动记录操作日志，并在失败时自动重试
    Args:
        action_name: 操作名称，用于日志显示
        retry_count: 重试次数，默认使用全局配置settings.max_retry
    """
    retry_count = retry_count if retry_count is not None else settings.max_retry
    # 重试策略：最多重试retry_count次，指数退避，初始1秒，最大3秒间隔
    retry_decorator = retry(
        stop=stop_after_attempt(retry_count),
        wait=wait_exponential(multiplier=1, min=1, max=3),
        retry=retry_if_exception_type((ElementNotFoundError, WaitTimeoutError, CanNotClickError, JavaScriptError, OSError)),
        reraise=True,
        before_sleep=lambda retry_state: logger.warning(
            f"[{datetime.now().strftime('%Y-%m-%d %H:%M:%S.%f')[:-3]}] {action_name}失败，第{retry_state.attempt_number}次重试：{str(retry_state.outcome.exception())}"
        )
    )
    
    def decorator(func: Callable) -> Callable:
        func_with_retry = retry_decorator(func)
        
        def wrapper(*args, **kwargs) -> Any:
            timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S.%f")[:-3]
            
            # 兼容bound method和unbound method，正确获取实例对象self
            self = None
            if hasattr(func, '__self__'):
                self = func.__self__
                call_args = args
            elif args and hasattr(args[0], '__class__'):
                self = args[0]
                call_args = args[1:]
            else:
                call_args = args
            
            # 格式化参数显示，避免过长
            args_str = ", ".join(repr(arg) for arg in call_args[:3])
            if len(call_args) > 3:
                args_str += ", ..."
            kwargs_str = ", ".join(f"{k}={repr(v)}" for k, v in list(kwargs.items())[:3])
            if len(kwargs) > 3:
                kwargs_str += ", ..."
            params = []
            if args_str:
                params.append(args_str)
            if kwargs_str:
                params.append(kwargs_str)
            params_str = ", ".join(params)
            
            log_msg = f"[{timestamp}] {action_name}({params_str})"
            logger.debug(log_msg)
            
            # 写入实例的追踪日志
            trace_log = getattr(self, "_trace_log", None)
            if isinstance(trace_log, list):
                trace_log.append(log_msg)
            
            try:
                result = func_with_retry(*args, **kwargs)
                return result
            except Exception as e:
                err_msg = f"[{timestamp}] {action_name}失败（已重试{retry_count}次）：{str(e)}"
                logger.error(err_msg)
                if isinstance(trace_log, list):
                    trace_log.append(err_msg)
                raise
        
        # 保留原函数元信息，兼容特殊对象
        try:
            wrapper.__name__ = getattr(func, '__name__', 'unknown')
            wrapper.__doc__ = getattr(func, '__doc__', '')
        except Exception:
            pass
        
        return wrapper
    return decorator
