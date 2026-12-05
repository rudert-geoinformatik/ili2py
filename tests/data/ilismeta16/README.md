The `imd` and `xsd` from `ili` was created
with ili2c (as it is stated as sender in the `imd`).

`IlisMeta16.ili` is the published metamodel (`VERSION "2022-10-10"`, refman 2.4). Its `imd` is the oracle
for the metamodel of ili2py, so it is compiled with the same ili2c version as the test models
(`ILI2C_VERSION` in the `Makefile`). It is recreated only on purpose, e.g. with a new ili2c version:

```shell
make recreate-ilismeta16
```

which runs

```shell
java -jar <path-to-ili2c>/ili2c.jar -oIMD16 --out ./IlisMeta16.imd ./IlisMeta16.ili
java -jar <path-to-ili2c>/ili2c.jar -oXSD --out ./ ./IlisMeta16.ili
```

`ili2c/IlisMeta16.ili` is ili2c's own variant of the metamodel (`VERSION "2024-01-10ceis"`), the one ili2c writes
its `imd` after. It is copied from `standard/IlisMeta16.ili` of https://github.com/claeis/ili2c
(commit `cbccff35fc98fdfa370e42e3bb39bb4edd70a658`) and serves as source of the second metamodel version.
Compared to `2022-10-10` it adds `ExistenceDef` as structure (instead of the association), `SetConstraint.PerBasket`
and the operations `Nested`, `Add` and `Sub`.

`ili2c/IlisMeta16.imd` is compiled from it the same way (also by `make recreate-ilismeta16`), the oracle of the
second metamodel version. ili2c declares `GenericDef` embedded in both `imd`, while it writes `GenericDef` as link object
with OID (refman 2.4, 4.3.9), the core follows the refman.
