# SQLite Data Accelerator

The `sqlite` acceleration engine was removed in Spice `v2.5`, so this recipe no longer runs. A dataset or view that sets `acceleration.engine: sqlite` fails to load, and the rest of the Spicepod loads normally.

Spice Cayenne is the only data accelerator and the default, so an `acceleration` block without `engine` uses it. Follow the [Cayenne Data Accelerator](../../cayenne/README.md) recipe instead.

To move an existing SQLite acceleration to Cayenne, follow [Migrating to Spice Cayenne](https://spiceai.org/docs/components/data-accelerators/cayenne/migration). An acceleration that holds data its source does not have, such as rows written with `write_mode: acceleration`, must be moved while still on `v2.4`.
