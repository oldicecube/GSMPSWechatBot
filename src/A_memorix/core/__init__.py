"""Lazy A_memorix exports keep storage-only clients independent of legacy runtimes."""
from importlib import import_module

_EXPORTS = {'VectorStore': ('.storage', 'VectorStore'),
 'GraphStore': ('.storage', 'GraphStore'),
 'MetadataStore': ('.storage', 'MetadataStore'),
 'ImportStrategy': ('.storage', 'ImportStrategy'),
 'KnowledgeType': ('.storage', 'KnowledgeType'),
 'parse_import_strategy': ('.storage', 'parse_import_strategy'),
 'resolve_stored_knowledge_type': ('.storage', 'resolve_stored_knowledge_type'),
 'detect_knowledge_type': ('.storage', 'detect_knowledge_type'),
 'select_import_strategy': ('.storage', 'select_import_strategy'),
 'should_extract_relations': ('.storage', 'should_extract_relations'),
 'get_type_display_name': ('.storage', 'get_type_display_name'),
 'EmbeddingAPIAdapter': ('.embedding', 'EmbeddingAPIAdapter'),
 'create_embedding_api_adapter': ('.embedding', 'create_embedding_api_adapter'),
 'DualPathRetriever': ('.retrieval', 'DualPathRetriever'),
 'RetrievalStrategy': ('.retrieval', 'RetrievalStrategy'),
 'RetrievalResult': ('.retrieval', 'RetrievalResult'),
 'DualPathRetrieverConfig': ('.retrieval', 'DualPathRetrieverConfig'),
 'TemporalQueryOptions': ('.retrieval', 'TemporalQueryOptions'),
 'FusionConfig': ('.retrieval', 'FusionConfig'),
 'GraphRelationRecallConfig': ('.retrieval', 'GraphRelationRecallConfig'),
 'RelationIntentConfig': ('.retrieval', 'RelationIntentConfig'),
 'PersonalizedPageRank': ('.retrieval', 'PersonalizedPageRank'),
 'PageRankConfig': ('.retrieval', 'PageRankConfig'),
 'create_ppr_from_graph': ('.retrieval', 'create_ppr_from_graph'),
 'DynamicThresholdFilter': ('.retrieval', 'DynamicThresholdFilter'),
 'ThresholdMethod': ('.retrieval', 'ThresholdMethod'),
 'ThresholdConfig': ('.retrieval', 'ThresholdConfig'),
 'SparseBM25Index': ('.retrieval', 'SparseBM25Index'),
 'SparseBM25Config': ('.retrieval', 'SparseBM25Config'),
 'RelationWriteService': ('.utils', 'RelationWriteService'),
 'RelationWriteResult': ('.utils', 'RelationWriteResult')}
__all__ = list(_EXPORTS)


def __getattr__(name):
    if name not in _EXPORTS:
        raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
    module, attribute = _EXPORTS[name]
    value = getattr(import_module(module, __name__), attribute)
    globals()[name] = value
    return value
