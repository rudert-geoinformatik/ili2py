Small models of ili2py for associations with attributes, in INTERLIS 2.3 and 2.4, compiled with ili2c 5.6.9.

- `BuildingAddress` is embedded in `Address` (role `Building` at most 1), its attributes come along in the role
  element: `<Building REF="g1"><Assoc23_V1.Links.BuildingAddress>...</...></Building>` (2.3),
  `<A:Building ili:ref="g1"><A:BuildingAddress>...</A:BuildingAddress></A:Building>` (2.4)
- `Ownership` is transferred as own class (both roles `{0..*}`) with its attribute `Share` after the roles and a TID,
  since it defines an OID (`OID AS INTERLIS.UUIDOID`)

The XTFs pass ilivalidator 1.15.0.
