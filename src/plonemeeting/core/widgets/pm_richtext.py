# -*- coding: utf-8 -*-

from __future__ import absolute_import, print_function

from AccessControl import Unauthorized
from plone import api
from plone.app.z3cform.interfaces import IRichTextWidget
from plone.app.z3cform.widgets.richtext import RichTextWidget
from plone.autoform.interfaces import WRITE_PERMISSIONS_KEY
from plone.dexterity.events import EditBegunEvent
from plone.protect import CheckAuthenticator
from Products.Five import BrowserView
from Products.Five.browser.pagetemplatefile import ViewPageTemplateFile
from plonemeeting.core.interfaces import IMeetingItem
from plonemeeting.core.utils import checkMayQuickEdit
from plonemeeting.core.utils import get_dx_widget
from plonemeeting.core.utils import get_permission_title
from plonemeeting.core.utils import mark_empty_tags
from plonemeeting.core.utils import set_field_from_ajax
from z3c.form.interfaces import DISPLAY_MODE
from z3c.form.interfaces import IFieldWidget
from z3c.form.interfaces import INPUT_MODE
from z3c.form.widget import FieldWidget
from z3c.form.widget import Widget
from zope.event import notify
from zope.interface import implementer
from zope.interface import implementer_only

import json


class IPMRichTextWidget(IRichTextWidget):
    """Marker interface for PM RichText Widget"""


def quick_edit_js_open(hook_id, field_name, base_url):
    """Return the JS call that opens the quick edit of p_field_name.
       p_hook_id is the id of the element that holds the field."""
    return u"pmQuickEditOpen('{0}', '{1}', '{2}')".format(
        hook_id, field_name, base_url)


def may_quick_edit_field(obj, field_name):
    """Return True when the current user may quick edit p_field_name on p_obj.
       p_field_name is the DX field name. A locked p_obj is not editable."""
    if obj.restrictedTraverse('@@plone_lock_info').is_locked_for_current_user():
        return False
    widget = get_dx_widget(obj, field_name)
    if hasattr(widget, 'may_edit'):
        return widget.may_edit()
    return obj.mayQuickEdit(field_name)


@implementer_only(IPMRichTextWidget)
class PMRichTextWidget(RichTextWidget):
    """ """

    @property
    def portal_url(self):
        """ """
        return api.portal.get().absolute_url()

    def may_edit(self):
        """This field may sometimes be edited using specific write permissions."""
        res = False
        # when used in a datagrid field, sometimes we get strange content...
        if 'ajax_load' not in self.request.form and not isinstance(self.context, dict):
            portal_types = api.portal.get_tool('portal_types')
            fti = portal_types[self.context.portal_type]
            schema = fti.lookupSchema()
            write_permissions = schema.queryTaggedValue(WRITE_PERMISSIONS_KEY, {})
            write_perm = write_permissions.get(self.__name__, 'cmf.ModifyPortalContent')
            if checkMayQuickEdit(self.context, permission=get_permission_title(write_perm)):
                # check that context is not locked
                res = not self.context.restrictedTraverse(
                    '@@plone_lock_info').is_locked_for_current_user()
        return res

    def need_to_refresh_page(self):
        """ """
        return False

    def js_on_load(self):
        """ """
        return self.need_to_refresh_page() and 'javascript:refreshPageIfNeeded()' or ''

    def js_on_click(self):
        """ """
        return quick_edit_js_open(
            'hook_{0}'.format(self.__name__),
            self.__name__,
            self.context.absolute_url())

    def render(self):
        """The display mode uses the PM template. It shows the label, the
           state of the field and the quick edit. The Plone widget returns
           only the value of the field."""
        if self.mode == DISPLAY_MODE:
            return Widget.render(self)
        return super(PMRichTextWidget, self).render()

    def display_value(self, value):
        """ """
        value = mark_empty_tags(self.context, value)
        return value

    def display_klass(self):
        """The CSS classes of the value without the patterns. A pattern
           class such as "pat-tinymce" starts an editor on the value."""
        return u' '.join(
            css_class for css_class in (self.klass or u'').split()
            if not css_class.startswith('pat-'))

    def is_filled(self):
        """True when the field holds a text."""
        value = self.value
        if hasattr(value, 'output_relative_to'):
            value = value.output_relative_to(self.context)
        return bool(value and value.strip())


@implementer(IFieldWidget)
def PMRichTextFieldWidget(field, request):
    return FieldWidget(field, PMRichTextWidget(request))


class RichTextEdit(BrowserView):
    """Render the TinyMCE editor of a rich text field for the quick edit."""

    def __init__(self, context, request):
        self.context = context
        self.request = request
        self.portal_url = api.portal.get().absolute_url()
        self.context_url = context.absolute_url()

    def __call__(self, field_name):
        """ """
        from plonemeeting.core.content.meetingconfig import _at_to_dx
        self.field_name = _at_to_dx(field_name)
        if not may_quick_edit_field(self.context, self.field_name):
            # the page reloads and shows why the field is not editable
            self.request.response.setStatus(409)
            return u''
        # notify that edit begun, will especially lock content
        notify(EditBegunEvent(self.context))
        self.widget = get_dx_widget(self.context, self.field_name, mode=INPUT_MODE)
        return self.index()


class RichTextSave(BrowserView):
    """Save the content of a rich text field sent by the quick edit.
       p_close is true when the editor closes after the save.
       Return JSON. "reload" tells the page to reload, when the save
       invalidated the advices of an item."""

    def __call__(self, field_name, field_content, close=False):
        """ """
        from plonemeeting.core.content.meetingconfig import _at_to_dx
        if self.request.method != 'POST':
            raise Unauthorized
        CheckAuthenticator(self.request)
        field_name = _at_to_dx(field_name)
        if not may_quick_edit_field(self.context, field_name):
            raise Unauthorized
        # keep the lock while the editor stays open
        unlock = close in (True, 'true', '1')
        if IMeetingItem.providedBy(self.context):
            need_reload = bool(self.context.willInvalidateAdvices())
            self.context.setFieldFromAjax(field_name, field_content, unlock=unlock)
        else:
            need_reload = False
            set_field_from_ajax(self.context, field_name, field_content, unlock=unlock)
        self.request.response.setHeader('Content-Type', 'application/json')
        return json.dumps({'reload': need_reload})


class RichTextDisplay(BrowserView):
    """Render a rich text field as the view of its context shows it.
       The quick edit calls it when the editor closes."""

    item_template = ViewPageTemplateFile('pm_richtext_item_field.pt')

    def __call__(self, field_name):
        """p_field_name is the name the page uses in the id of the hook."""
        self.field_name = field_name
        if IMeetingItem.providedBy(self.context):
            tool = api.portal.get_tool('portal_plonemeeting')
            cfg = tool.getMeetingConfig(self.context)
            self.used_attrs = cfg.used_item_attributes
            return self.item_template()
        return get_dx_widget(self.context, field_name).render()
