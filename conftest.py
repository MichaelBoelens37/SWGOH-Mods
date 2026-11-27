"""pytest setup shared by every test folder (pytest loads this automatically)."""
import mongomock.collection

_add_update = mongomock.collection.BulkOperationBuilder.add_update


def _add_update_ignoring_sort(self, *args, sort=None, **kwargs):
    return _add_update(self, *args, **kwargs)


mongomock.collection.BulkOperationBuilder.add_update = _add_update_ignoring_sort
