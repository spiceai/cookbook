# In-Memory Arrow Data Accelerator

The `arrow` acceleration engine is deprecated in Spice `v2.4` and removed in `v2.5`, so this recipe is retired. In `v2.5`, a dataset or view that sets `acceleration.engine: arrow` fails to load, and the rest of the Spicepod loads normally.

The runtime logs:

```console
ERROR runtime::init::dataset: Failed to load dataset '<name>': the acceleration engine `arrow` is no longer supported as of v2.5 and cannot be used. Set `acceleration.engine: cayenne`, or remove `engine` to use the default, which is `cayenne`, then delete the old engine's acceleration files and snapshots. See: https://spiceai.org/docs/components/data-accelerators/cayenne/migration
```

Spice Cayenne is the default data accelerator, and the only one from `v2.5`, so an `acceleration` block without `engine` uses it. Follow the [Cayenne Data Accelerator](../cayenne/README.md) recipe instead. An in-memory Arrow acceleration becomes an in-memory Cayenne acceleration, Cayenne's default `mode`.

To move an existing Arrow acceleration to Cayenne, follow [Migrating to Spice Cayenne](https://spiceai.org/docs/components/data-accelerators/cayenne/migration). An acceleration that holds data its source does not have, such as rows written with `write_mode: acceleration`, must be moved while still on `v2.4`.
