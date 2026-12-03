# PostgreSQL Data Accelerator

The `postgres` acceleration engine is deprecated in Spice `v2.4` and removed in `v2.5`, so this recipe is retired. In `v2.5`, a dataset or view that sets `acceleration.engine: postgres` fails to load, and the rest of the Spicepod loads normally.

Spice Cayenne is the default data accelerator, and the only one from `v2.5`, so an `acceleration` block without `engine` uses it. Follow the [Cayenne Data Accelerator](../../cayenne/README.md) recipe instead. To read or write PostgreSQL tables, use the [PostgreSQL Data Connector](../connector/README.md) recipe, which is not affected.

To move an existing PostgreSQL acceleration to Cayenne, follow [Migrating to Spice Cayenne](https://spiceai.org/docs/components/data-accelerators/cayenne/migration). An acceleration that holds data its source does not have, such as rows written with `write_mode: acceleration`, must be moved while still on `v2.4`.
