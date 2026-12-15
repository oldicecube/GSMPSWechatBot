"""Lazy A_memorix exports keep storage-only clients independent of legacy runtimes."""
from importlib import import_module

_EXPORTS = {'SearchRuntimeBundle': ('.search_runtime_initializer', 'SearchRuntimeBundle'),
 'SearchRuntimeInitializer': ('.search_runtime_initializer', 'SearchRuntimeInitializer'),
 'build_search_runtime': ('.search_runtime_initializer', 'build_search_runtime'),
 'KernelSearchRequest': ('.sdk_memory_kernel', 'KernelSearchRequest'),
 'SDKMemoryKernel': ('.sdk_memory_kernel', 'SDKMemoryKernel')}
__all__ = list(_EXPORTS)


def __getattr__(name):
    if name not in _EXPORTS:
        raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
    module, attribute = _EXPORTS[name]
    value = getattr(import_module(module, __name__), attribute)
    globals()[name] = value
    return value
