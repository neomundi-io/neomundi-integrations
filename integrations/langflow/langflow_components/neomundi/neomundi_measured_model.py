# Load the NeoMundi component into LangFlow from a components folder:
#   LANGFLOW_COMPONENTS_PATH=/path/to/integrations/langflow/langflow_components
# The package `langflow_neomundi` must be installed in LangFlow's environment.
from langflow_neomundi.component import NeoMundiMeasuredModelComponent


class NeoMundiMeasuredModel(NeoMundiMeasuredModelComponent):
    pass
