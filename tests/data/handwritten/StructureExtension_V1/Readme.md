Small INTERLIS 2.3 and 2.4 models of ili2py for structure attributes holding an extension of their structure, compiled
with ili2c 5.6.9. A value can be of any concrete structure extending the declared one (refman 2.4, 3.6.4), the element
of the value tells which one (refman 2.3, 3.3.11.12; refman 2.4, 4.3.11.12):

- `Address (ABSTRACT)`, `PostalAddress EXTENDS Address` on model level, `Data.ForeignAddress EXTENDS PostalAddress` in
  the topic
- `Person.Home : PostalAddress`: the declared structure itself or `ForeignAddress`
- `Person.Addresses : BAG {0..*} OF Address`: the abstract structure, only by its extensions `PostalAddress` and
  `ForeignAddress`

The extensions stay in the model of the declared structure: ilivalidator (iox-ili `Validator.validateAttrValue`) takes
an extension of another model only if the structure lies in a topic extended by it, a structure on model level only
from its own model. Refman 2.4, 3.6.4 considers structures of other topics only if they are listed explicitly.

The XTFs pass ilivalidator 1.15.0.
