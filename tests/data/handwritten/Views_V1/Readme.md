Small models of ili2py for views in the transfer, in INTERLIS 2.3 and 2.4, compiled with ili2c 5.6.9. Only the views
of a `VIEW TOPIC` which are not `TRANSIENT` are transferred (refman 2.3 3.3.8, 2.4 4.3.8). The case is taken from
the model `DataTest1` of iox-ili (`src/test/data/Xtf24Reader/dataSection`, MIT license), cut down to views.

- `TopicA.ViewInTopic` is a view in a normal topic, not transferred
- `TopicViewA.ViewAllOf` (`ALL OF base` and an attribute of its own) and `TopicViewA.ViewSelection` (one attribute of
  the base, `attr2 := base -> attr2`) are transferred, with TID and their attributes in the order of the view:
  `<Views23_V1.TopicViewA.ViewAllOf TID="oid3">` (2.3), `<Views24_V1:ViewAllOf ili:tid="oid3">` (2.4)
- `TopicViewA.ViewTransient` is `TRANSIENT`, not transferred. ili2c does not write `Transient` of a view into the IMD
  (https://github.com/claeis/ili2c/issues/172), so ili2py renders a class for it until it does.

The XTFs hold a basket of `TopicA` and one of `TopicViewA` and pass ilivalidator 1.15.0.
