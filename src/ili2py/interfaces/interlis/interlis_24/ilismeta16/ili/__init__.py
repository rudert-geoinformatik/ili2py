"""
The core: MODEL IlisMeta16 as `IlisMeta16.ili` defines it, the description of every INTERLIS
model, stateless. The conventions of the core classes (`metamodel`) and one package per topic
(`model_data`, later `model_translation`). How an IMD encodes it is the business of
`io.interlis.interlis_24.ilismeta16.imd`, which uses the core, never the other way round.

The package above (`ImdTransfer`) is the binding of the old `Imd16Reader`, it goes with it.
"""
