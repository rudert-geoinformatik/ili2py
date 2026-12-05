The core: MODEL IlisMeta16 as python dataclasses, one class per class, structure and association
of [IlisMeta16.ili](../../../../../../../tests/data/ilismeta16/IlisMeta16.ili), with the names of
IlisMeta16 and the fields in the order of their definition. The conventions are in
[metamodel.py](metamodel.py), one package per topic (`model_data`, `model_translation`), one
module per section comment of the ili.

The baseline is the published model, `VERSION "2022-10-10"` (refman 2.4). ili2c writes its IMDs
after a variant of its own, [ili2c/IlisMeta16.ili](../../../../../../../tests/data/ilismeta16/ili2c/IlisMeta16.ili)
(`VERSION "2024-01-10ceis"`). Both are versions of the core (`MetamodelVersion`): a class or field
tells the versions it belongs to, the core itself does not split.

# Where logic belongs

```mermaid
flowchart LR
    core["core<br/>interfaces/.../ilismeta16/ili<br/>what IlisMeta16 defines"]
    imd["IMD layer<br/>formats/.../ilismeta16/imd<br/>how an IMD encodes it"]
    cortex["Cortex<br/>navigation and queries"]
    imd --> core
    cortex --> core
```

- **Core**: what IlisMeta16 defines and logic local to one element: defaults of MANDATORY
  values, values derived from the element itself, invariants (an ABSTRACT class has no
  objects). Identity is the OID, a reference or role holds an `ElementRef`, every association
  is a class of its own, ORDERED is the order of the link objects.
- **IMD layer** (`formats.interlis.interlis_24.ilismeta16.imd`): everything of the transfer, computed
  from the core after refman 2.4, 4.3.7 and 4.3.9: tid, embedding of associations, transfer
  order, `order_pos`, the metamodel version of an IMD. It uses the core, never the other way
  round.
- **Cortex**: following references, navigation across elements, inherited and resolved
  views of a model. Consumers (Model Baker, open-dmav) use it, not the core classes directly.

A change of the metamodel touches the core and its local logic, a change of the encoding the
IMD layer, neither the consumers.

# Version log

Differences of each version to `2022-10-10`. A new version is added to `MetamodelVersion`, its
additions are marked on the classes and fields (`versions=`, `value_versions=`, `names=`), the
IMD layer gets a spec builder for it.

## 2022-10-10

The published model, the baseline. Points where the model itself is in the way:

- `ASSOCIATION ExistenceDef` (`ExistenceDefAssociation` in the core, `name="ExistenceDef"`):
  `EXISTENCE CONSTRAINT Attr REQUIRED IN Class:Attr OR Class:Attr` (refman 2.4, 3.12) needs an
  attribute path per class, the association holds the class only. Its role
  `ExistenceConstraint -<#>` is a composition, so a class can be required by one existence
  constraint at most, and `ExistsIn` is not EXTERNAL, though the class can be in another model.
  The core holds it as defined, an IMD of it is read and written (tested with a built IMD,
  ili2c never writes one). Upstream issue candidate (IlisMeta16).

## 2024-01-10ceis

ili2c's variant (ili2c `standard/IlisMeta16.ili`, commit `cbccff3`), written by ili2c from
5.6.9 on. It reshapes `ExistenceDef` and adds what the grammar of refman 2.4 has but the
published model misses:

| Difference | Core | Reason (refman 2.4) |
|---|---|---|
| `STRUCTURE ExistenceDef` (`ExistsIn`, `Attr`) instead of the association, `ExistenceConstraint.RequiredIn : BAG {1..*} OF ExistenceDef` | `ExistenceDef`, `ExistenceConstraint.RequiredIn` (`ILI2C_ADDITIONS`), the association `PUBLISHED_ONLY` | 3.12: an attribute path per class of `REQUIRED IN`; EXTERNAL reference to the class |
| `SetConstraint.PerBasket` | `PerBasket` (`ILI2C_ADDITIONS`) | 3.12: `SET CONSTRAINT (BASKET)` |
| `UnaryExpr.Operation` value `Nested` | `value_versions={"Nested": ...}` | 3.13: `'(' Logical-Expression ')'` without `NOT` |
| `CompoundExpr.Operation` values `Add`, `Sub` | `value_versions={"Add": ..., "Sub": ...}` | 3.13: `Term0` with `'+'` and `'-'` |

## What ili2c writes differently from both models

Behaviour of ili2c's `Imd16Generator` (5.6.9), not of the models. The core follows the models
and the refman; the differences are known in the reader and writer (`imd/writer.py`):

- **`GenericDef`** has an OID, so after refman 2.4, 4.3.9 it is not embedded; ili2c writes it as
  link object, but its IMD of IlisMeta16 declares it embedded and lists `GenericDef.Context` as
  transfer element of the domain types. The core follows the refman and ili2c's data.
- **MANDATORY values omitted** on some paths: `Generic`, `Abstract`, `Final` of types reached
  without their attribute and of `RenamedBaseView`, `Generic` of `AnyOIDType`, `Transient` of
  `View`, `Mandatory` of a `MultiValue`. Such an IMD is not valid against IlisMeta16. The core
  has defaults for them (`default=` on the field), the writer writes them. Upstream issue
  candidate (ili2c).
- **Dangling reference `Objects`** in the arguments of the `areAreas*` functions
  (`ARefOf.Of`, an unqualified name of the formal argument). Read as `ElementRef`, resolving it
  is the business of `Cortex`. Upstream issue reported.
- **IMDs before 5.6.9** are wrong in places and rejected by the reader (sender check), the
  model has to be compiled again.
