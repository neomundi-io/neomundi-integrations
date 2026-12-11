from dify_plugin import DifyPluginEnv, Plugin

# One HTTPS call per measurement, with a 30 s timeout (dify_neomundi/core.py).
plugin = Plugin(DifyPluginEnv(MAX_REQUEST_TIMEOUT=60))

if __name__ == "__main__":
    plugin.run()
