# -*- coding: utf-8 -*-
#
# File: testForms.py
#
# GNU General Public License (GPL)
#

from __future__ import absolute_import, print_function

from imio.helpers.content import richtextval
from imio.history.interfaces import IImioHistory
from plone.app.textfield.value import RichTextValue
from plone.dexterity.events import EditCancelledEvent
from plone.dexterity.interfaces import IDexterityFTI
from plone.dexterity.utils import createContentInContainer
from plonemeeting.core.browser.meetingitem import _FIELD_VISIBILITY
from plonemeeting.core.browser.meetingitem import MeetingItemAddForm
from plonemeeting.core.browser.meetingitem import MeetingItemEditForm
from plonemeeting.core.config import NO_COMMITTEE
from plonemeeting.core.config import WriteDecision
from plonemeeting.core.config import WriteInternalNotes
from plonemeeting.core.tests.PloneMeetingTestCase import PloneMeetingTestCase
from zope.component import getAdapter
from zope.component import getUtility
from zope.event import notify
from zope.i18n import translate

import unittest


class testForms(PloneMeetingTestCase):
    """Tests for the DX MeetingItem Add/Edit forms — port of the AT
    visibility helpers (``attribute_is_used``, ``show_*``)."""

    def _make_form(self, FormCls, context):
        """Instantiate the form, wire the FTI, and run updateFields()."""
        form = FormCls(context, self.request)
        # Mimic plone.dexterity.browser.add.DefaultAddView for AddForm
        if FormCls is MeetingItemAddForm:
            from plone.dexterity.interfaces import IDexterityFTI
            from zope.component import getUtility
            portal_type = 'MeetingItem{0}'.format(self.meetingConfig.short_name)
            form.portal_type = portal_type
            form.ti = getUtility(IDexterityFTI, name=portal_type)
        form.update()
        return form

    def _visible_field_names(self, form):
        """Return the union of visible field names across the default
        fieldset and all named groups."""
        names = set(form.fields.keys())
        for group in getattr(form, 'groups', []) or []:
            names.update(group.fields.keys())
        return names

    def _visible_field_titles(self, form):
        """Return translated titles for every visible widget across all groups."""
        titles = []
        for widget in form.widgets.values():
            titles.append(translate(widget.label, context=self.request))
        for group in getattr(form, 'groups', []) or []:
            for widget in group.widgets.values():
                titles.append(translate(widget.label, context=self.request))
        return titles

    def test_pm_AddForm_renders_fieldsets(self):
        """The Add form should expose the named fieldsets we declared
        (proposal, scheduling, decision, ...)."""
        self.changeUser('pmCreator1')
        pmFolder = self.getMeetingFolder()
        form = self._make_form(MeetingItemAddForm, pmFolder)
        group_names = {g.__name__ for g in (form.groups or [])}
        # Only assert the ones that won't be entirely empty under the
        # default test config — proposal at minimum should exist.
        self.assertIn('proposal', group_names)
        self.assertIn('decision', group_names)

    def test_pm_AddForm_hides_unused_attributes(self):
        """With ``detailed_description`` not in cfg.used_item_attributes,
        the field should not be rendered on the Add form."""
        cfg = self.meetingConfig
        cfg.used_item_attributes = [
            attr for attr in cfg.used_item_attributes
            if attr != 'detailed_description'
        ]
        self.changeUser('pmCreator1')
        pmFolder = self.getMeetingFolder()
        form = self._make_form(MeetingItemAddForm, pmFolder)
        visible = self._visible_field_names(form)
        self.assertNotIn('detailed_description', visible)
        # description (no condition) is always present
        self.assertIn('description', visible)

    def test_pm_AddForm_shows_used_attributes(self):
        """When an attribute is added to cfg.used_item_attributes, the
        corresponding field becomes visible on the Add form."""
        cfg = self.meetingConfig
        cfg.used_item_attributes = list(set(
            list(cfg.used_item_attributes) + ['detailed_description', 'category']
        ))
        self.changeUser('pmCreator1')
        pmFolder = self.getMeetingFolder()
        form = self._make_form(MeetingItemAddForm, pmFolder)
        visible = self._visible_field_names(form)
        self.assertIn('detailed_description', visible)
        self.assertIn('category', visible)

    def test_pm_AddForm_no_duplicate_labels(self):
        """Regression — when the clone-to-other-MC fields are NOT in
        ``cfg.used_item_attributes``, none of them should render and the
        ``other_meeting_configs_clonable_to_field_*`` clones (which share
        i18n msgids with the main ``description`` / ``motivation`` /
        ``decision*`` fields) should not produce duplicate visible labels."""
        cfg = self.meetingConfig
        # Ensure no clonable-to-other-MC fields are enabled
        cfg.used_item_attributes = [
            attr for attr in cfg.used_item_attributes
            if not attr.startswith('other_meeting_configs_clonable_to_field_')
        ]
        self.changeUser('pmCreator1')
        pmFolder = self.getMeetingFolder()
        form = self._make_form(MeetingItemAddForm, pmFolder)
        titles = [t for t in self._visible_field_titles(form) if t]
        # No translated label should appear twice.
        seen = {}
        for t in titles:
            seen[t] = seen.get(t, 0) + 1
        duplicates = [t for t, n in seen.items() if n > 1]
        self.assertEqual(duplicates, [],
                         "Duplicate field labels: {0}".format(duplicates))

    def test_pm_EditForm_shows_fields_protected_by_write_decision(self):
        """The field write permissions are registered permission ids.
        The edit form shows ``decision`` and ``motivation`` to a user who
        has 'PloneMeeting: Write decision'. It omits a field protected by a
        permission that the user does not have."""
        self._enableField(['motivation', 'internal_notes'])
        self.changeUser('pmCreator1')
        item = self.create('MeetingItem')
        self.assertTrue(self.hasPermission(WriteDecision, item))
        self.assertFalse(self.hasPermission(WriteInternalNotes, item))
        form = self._make_form(MeetingItemEditForm, item)
        visible = self._visible_field_names(form)
        self.assertIn('decision', visible)
        self.assertIn('motivation', visible)
        self.assertNotIn('internal_notes', visible)

    def _field_errors(self, form, field_name):
        '''Messages of the errors of p_field_name after extracting the form data.'''
        errors = form.extractData()[1] or ()
        return [error.error.args[0] for error in errors
                if error.widget.__name__ == field_name]

    def test_pm_EditForm_category_and_classifier_using_groups(self):
        '''The edit form refuses a category or a classifier that the selected
           proposing group may not use (MeetingCategory.using_groups).'''
        cfg = self.meetingConfig
        self._enableField(['category', 'classifier'])
        self._addPrincipalToGroup('pmCreator1', self.vendors_creators)
        self.changeUser('pmCreator1')
        item = self.create('MeetingItem')
        self.assertEqual(item.getProposingGroup(), self.developers_uid)
        category = cfg.categories.development
        classifier = cfg.classifiers.classifier1
        category.using_groups = [self.vendors_uid]
        classifier.using_groups = [self.vendors_uid]
        category_msg = translate('category_not_available_for_proposing_group',
                                 domain='PloneMeeting',
                                 context=self.request)
        classifier_msg = translate('classifier_not_available_for_proposing_group',
                                   domain='PloneMeeting',
                                   context=self.request)
        form = self._make_form(MeetingItemEditForm, item)
        self.request.form['form.widgets.category'] = [category.getId()]
        self.request.form['form.widgets.classifier'] = [classifier.getId()]
        # the proposing group of the item may not use them
        self.assertEqual(self._field_errors(form, 'category'), [category_msg])
        self.assertEqual(self._field_errors(form, 'classifier'), [classifier_msg])
        self.assertTrue(form.widgets['category'].error)
        # the proposing group selected in the form may use them
        self.request.form['form.widgets.proposing_group'] = [self.vendors_uid]
        self.assertEqual(self._field_errors(form, 'category'), [])
        self.assertEqual(self._field_errors(form, 'classifier'), [])
        # categories usable by the proposing group selected in the form
        category.using_groups = [self.developers_uid]
        classifier.using_groups = []
        self.assertEqual(self._field_errors(form, 'category'), [category_msg])
        self.assertEqual(self._field_errors(form, 'classifier'), [])
        self.request.form['form.widgets.proposing_group'] = [self.developers_uid]
        self.assertEqual(self._field_errors(form, 'category'), [])

    def test_pm_AddForm_category_using_groups_with_group_in_charge(self):
        '''The add form reads the proposing group of
           'proposing_group_with_group_in_charge' to check the category.'''
        cfg = self.meetingConfig
        self._enableField(['category', 'proposing_group_with_group_in_charge'])
        self.developers.groups_in_charge = (self.vendors_uid, )
        self.changeUser('pmCreator1')
        pmFolder = self.getMeetingFolder()
        category = cfg.categories.development
        category.using_groups = [self.vendors_uid]
        category_msg = translate('category_not_available_for_proposing_group',
                                 domain='PloneMeeting',
                                 context=self.request)
        form = self._make_form(MeetingItemAddForm, pmFolder)
        self.assertIn('proposing_group_with_group_in_charge', self._visible_field_names(form))
        self.request.form['form.widgets.category'] = [category.getId()]
        self.request.form['form.widgets.proposing_group_with_group_in_charge'] = [
            '{0}__groupincharge__{1}'.format(self.developers_uid, self.vendors_uid)]
        self.assertEqual(self._field_errors(form, 'category'), [category_msg])
        category.using_groups = [self.developers_uid]
        self.assertEqual(self._field_errors(form, 'category'), [])
        # an item template is not checked
        self.changeUser('siteadmin')
        category.using_groups = [self.vendors_uid]
        portal_type = cfg.getItemTypeName(configType='MeetingItemTemplate')
        form = MeetingItemAddForm(cfg.itemtemplates, self.request)
        form.portal_type = portal_type
        form.ti = getUtility(IDexterityFTI, name=portal_type)
        form.update()
        self.assertEqual(self._field_errors(form, 'category'), [])

    def test_pm_Forms_proposing_group_required(self):
        '''The add form and the edit form refuse an item without proposing group.'''
        msg = translate('proposing_group_required', domain='PloneMeeting', context=self.request)
        self.changeUser('pmCreator1')
        form = self._make_form(MeetingItemAddForm, self.getMeetingFolder())
        self.request.form['form.widgets.proposing_group'] = ['--NOVALUE--']
        self.assertEqual(self._field_errors(form, 'proposing_group'), [msg])
        self.request.form['form.widgets.proposing_group'] = [self.developers_uid]
        self.assertEqual(self._field_errors(form, 'proposing_group'), [])
        # the user can only select a group for which he is a creator
        self.request.form['form.widgets.proposing_group'] = [self.vendors_uid]
        self.assertEqual(self._field_errors(form, 'proposing_group'), [msg])
        # edit form
        item = self.create('MeetingItem')
        form = self._make_form(MeetingItemEditForm, item)
        self.request.form['form.widgets.proposing_group'] = ['--NOVALUE--']
        self.assertEqual(self._field_errors(form, 'proposing_group'), [msg])
        self.request.form['form.widgets.proposing_group'] = [self.developers_uid]
        self.assertEqual(self._field_errors(form, 'proposing_group'), [])

    def test_pm_Forms_proposing_group_with_group_in_charge_required(self):
        '''The add form and the edit form refuse an item without value for
           'proposing_group_with_group_in_charge' when the config uses it.'''
        self._enableField('proposing_group_with_group_in_charge')
        self.developers.groups_in_charge = (self.vendors_uid, )
        msg = translate('proposing_group_with_group_in_charge_required',
                        domain='PloneMeeting',
                        context=self.request)
        name = 'proposing_group_with_group_in_charge'
        value = '{0}__groupincharge__{1}'.format(self.developers_uid, self.vendors_uid)
        self.changeUser('pmCreator1')
        form = self._make_form(MeetingItemAddForm, self.getMeetingFolder())
        # the field 'proposing_group' is not in the form
        self.assertNotIn('proposing_group', self._visible_field_names(form))
        self.request.form['form.widgets.' + name] = ['--NOVALUE--']
        self.assertEqual(self._field_errors(form, name), [msg])
        self.request.form['form.widgets.' + name] = [value]
        self.assertEqual(self._field_errors(form, name), [])
        # edit form
        item = self.create('MeetingItem')
        form = self._make_form(MeetingItemEditForm, item)
        self.request.form['form.widgets.' + name] = ['--NOVALUE--']
        self.assertEqual(self._field_errors(form, name), [msg])
        self.request.form['form.widgets.' + name] = [value]
        self.assertEqual(self._field_errors(form, name), [])

    def test_pm_Forms_groups_in_charge_required(self):
        '''The add form and the edit form refuse an item without group in charge
           when the config uses 'groups_in_charge'.'''
        cfg = self.meetingConfig
        self._enableField('groups_in_charge')
        cfg.setOrderedGroupsInCharge((self.vendors_uid, ))
        msg = translate('groupsInCharge_required', domain='PloneMeeting', context=self.request)
        self.changeUser('pmCreator1')
        form = self._make_form(MeetingItemAddForm, self.getMeetingFolder())
        self.request.form['form.widgets.groups_in_charge-empty-marker'] = '1'
        self.assertEqual(self._field_errors(form, 'groups_in_charge'), [msg])
        self.request.form['form.widgets.groups_in_charge'] = [self.vendors_uid]
        self.assertEqual(self._field_errors(form, 'groups_in_charge'), [])
        # edit form, the widget is not in the request
        del self.request.form['form.widgets.groups_in_charge']
        del self.request.form['form.widgets.groups_in_charge-empty-marker']
        item = self.create('MeetingItem')
        form = self._make_form(MeetingItemEditForm, item)
        self.assertEqual(self._field_errors(form, 'groups_in_charge'), [msg])
        self.request.form['form.widgets.groups_in_charge'] = [self.vendors_uid]
        self.assertEqual(self._field_errors(form, 'groups_in_charge'), [])
        # an item template is not checked
        self.changeUser('siteadmin')
        del self.request.form['form.widgets.groups_in_charge']
        portal_type = cfg.getItemTypeName(configType='MeetingItemTemplate')
        form = MeetingItemAddForm(cfg.itemtemplates, self.request)
        form.portal_type = portal_type
        form.ti = getUtility(IDexterityFTI, name=portal_type)
        form.update()
        self.request.form['form.widgets.proposing_group'] = ['--NOVALUE--']
        self.request.form['form.widgets.groups_in_charge-empty-marker'] = '1'
        self.assertEqual(self._field_errors(form, 'groups_in_charge'), [])
        self.assertEqual(self._field_errors(form, 'proposing_group'), [])

    def test_pm_Forms_category_and_classifier_required(self):
        '''The add form and the edit form refuse an item without category or
           without classifier when the config uses them.'''
        cfg = self.meetingConfig
        self._enableField(['category', 'classifier'])
        category_msg = translate('category_required', domain='PloneMeeting', context=self.request)
        classifier_msg = translate('classifier_required', domain='PloneMeeting', context=self.request)
        self.changeUser('pmCreator1')
        form = self._make_form(MeetingItemAddForm, self.getMeetingFolder())
        self.request.form['form.widgets.category'] = ['--NOVALUE--']
        self.request.form['form.widgets.classifier'] = ['--NOVALUE--']
        self.assertEqual(self._field_errors(form, 'category'), [category_msg])
        self.assertEqual(self._field_errors(form, 'classifier'), [classifier_msg])
        self.request.form['form.widgets.category'] = ['development']
        self.request.form['form.widgets.classifier'] = ['classifier1']
        self.assertEqual(self._field_errors(form, 'category'), [])
        self.assertEqual(self._field_errors(form, 'classifier'), [])
        # edit form
        item = self.create('MeetingItem')
        form = self._make_form(MeetingItemEditForm, item)
        self.request.form['form.widgets.category'] = ['--NOVALUE--']
        self.request.form['form.widgets.classifier'] = ['--NOVALUE--']
        self.assertEqual(self._field_errors(form, 'category'), [category_msg])
        self.assertEqual(self._field_errors(form, 'classifier'), [classifier_msg])
        self.request.form['form.widgets.category'] = ['development']
        self.request.form['form.widgets.classifier'] = ['classifier1']
        self.assertEqual(self._field_errors(form, 'category'), [])
        self.assertEqual(self._field_errors(form, 'classifier'), [])
        # an item template is not checked
        self.changeUser('siteadmin')
        portal_type = cfg.getItemTypeName(configType='MeetingItemTemplate')
        form = MeetingItemAddForm(cfg.itemtemplates, self.request)
        form.portal_type = portal_type
        form.ti = getUtility(IDexterityFTI, name=portal_type)
        form.update()
        self.request.form['form.widgets.category'] = ['--NOVALUE--']
        self.request.form['form.widgets.classifier'] = ['--NOVALUE--']
        self.assertEqual(self._field_errors(form, 'category'), [])
        self.assertEqual(self._field_errors(form, 'classifier'), [])

    def test_pm_EditForm_category_checked_when_only_proposing_group_changes(self):
        '''The edit form refuses the category of the item when the new
           proposing group may not use it. The category did not change.'''
        cfg = self.meetingConfig
        self._enableField('category')
        self._addPrincipalToGroup('pmCreator1', self.vendors_creators)
        category = cfg.categories.development
        category.using_groups = [self.developers_uid]
        msg = translate('category_not_available_for_proposing_group',
                        domain='PloneMeeting',
                        context=self.request)
        self.changeUser('pmCreator1')
        item = self.create('MeetingItem', category='development')
        self.assertEqual(item.category, 'development')
        self.assertEqual(item.getProposingGroup(), self.developers_uid)
        form = self._make_form(MeetingItemEditForm, item)
        self.request.form['form.widgets.category'] = ['development']
        self.request.form['form.widgets.proposing_group'] = [self.developers_uid]
        self.assertEqual(self._field_errors(form, 'category'), [])
        self.request.form['form.widgets.proposing_group'] = [self.vendors_uid]
        self.assertEqual(self._field_errors(form, 'category'), [msg])
        self.assertEqual(self._field_errors(form, 'proposing_group'), [])

    def test_pm_Forms_category_not_checked_when_not_used(self):
        '''The forms do not check a field that the config does not use:
           the field is not in the form.'''
        self._enableField('category', enable=False)
        self.changeUser('pmCreator1')
        form = self._make_form(MeetingItemAddForm, self.getMeetingFolder())
        self.assertNotIn('category', self._visible_field_names(form))
        self.request.form['form.widgets.proposing_group'] = [self.developers_uid]
        self.request.form['form.widgets.category'] = ['--NOVALUE--']
        self.assertEqual(self._field_errors(form, 'category'), [])
        self.assertEqual(self._field_errors(form, 'proposing_group'), [])
        item = self.create('MeetingItem')
        form = self._make_form(MeetingItemEditForm, item)
        self.assertNotIn('category', self._visible_field_names(form))
        self.assertEqual(self._field_errors(form, 'category'), [])

    def test_pm_Forms_committees_no_committee_alone(self):
        '''The add form and the edit form refuse "no committee" together with
           a committee.'''
        cfg = self.meetingConfig
        self._enableField('committees', related_to='Meeting')
        committee_id = cfg.committees[0]['row_id']
        msg = translate('can_not_select_no_committee_and_committee',
                        domain='PloneMeeting',
                        context=self.request)
        self.changeUser('pmManager')
        form = self._make_form(MeetingItemAddForm, self.getMeetingFolder())
        self.request.form['form.widgets.committees'] = [NO_COMMITTEE, committee_id]
        self.assertEqual(self._field_errors(form, 'committees'), [msg])
        self.request.form['form.widgets.committees'] = [NO_COMMITTEE]
        self.assertEqual(self._field_errors(form, 'committees'), [])
        # edit form
        item = self.create('MeetingItem')
        form = self._make_form(MeetingItemEditForm, item)
        self.request.form['form.widgets.committees'] = [NO_COMMITTEE, committee_id]
        self.assertEqual(self._field_errors(form, 'committees'), [msg])
        self.request.form['form.widgets.committees'] = [committee_id]
        self.assertEqual(self._field_errors(form, 'committees'), [])

    def test_pm_Forms_optional_advisers(self):
        '''The add form refuses two optional advisers for the same group.
           The edit form refuses to unselect an adviser that gave its advice.'''
        cfg = self.meetingConfig
        cfg.setItemAdviceStates(('itemcreated', ))
        cfg.item_advice_edit_states = ('itemcreated', )
        cfg.setCustomAdvisers([
            {'row_id': 'unique_id_123',
             'org': self.vendors_uid,
             'gives_auto_advice_on': '',
             'for_item_created_from': '2012/01/01',
             'for_item_created_until': '',
             'gives_auto_advice_on_help_message': '',
             'delay': '10',
             'delay_label': 'Delay label',
             'is_delay_calendar_days': '0'}, ])
        delay_aware = '{0}__rowid__unique_id_123'.format(self.vendors_uid)
        same_group_msg = translate('can_not_select_several_optional_advisers_same_group',
                                   domain='PloneMeeting',
                                   context=self.request)
        self.changeUser('pmManager')
        form = self._make_form(MeetingItemAddForm, self.getMeetingFolder())
        self.request.form['form.widgets.optional_advisers'] = [self.vendors_uid, delay_aware]
        self.assertEqual(self._field_errors(form, 'optional_advisers'), [same_group_msg])
        self.request.form['form.widgets.optional_advisers'] = [delay_aware]
        self.assertEqual(self._field_errors(form, 'optional_advisers'), [])
        # edit form, the adviser gave its advice
        item = self.create('MeetingItem', optionalAdvisers=(self.developers_uid, ))
        createContentInContainer(
            item,
            'meetingadvice',
            **{'advice_group': self.developers_uid,
               'advice_type': u'positive',
               'advice_comment': richtextval(u'My comment')})
        unselect_msg = translate('can_not_unselect_already_given_advice',
                                 mapping={'removedAdviser': self.developers.Title()},
                                 domain='PloneMeeting',
                                 context=self.request)
        form = self._make_form(MeetingItemEditForm, item)
        del self.request.form['form.widgets.optional_advisers']
        self.request.form['form.widgets.optional_advisers-empty-marker'] = '1'
        self.assertEqual(self._field_errors(form, 'optional_advisers'), [unselect_msg])
        self.request.form['form.widgets.optional_advisers'] = [self.vendors_uid]
        self.assertEqual(self._field_errors(form, 'optional_advisers'), [unselect_msg])
        self.request.form['form.widgets.optional_advisers'] = [self.developers_uid, self.vendors_uid]
        self.assertEqual(self._field_errors(form, 'optional_advisers'), [])

    def test_pm_EditForm_item_assembly_format(self):
        '''The edit form refuses an item assembly in which a "[[" has no "]]".'''
        msg = translate('Please check that opening "[[" have corresponding closing "]]".',
                        domain='PloneMeeting',
                        context=self.request)
        self.changeUser('pmManager')
        self.create('Meeting')
        item = self.create('MeetingItem', decision=self.decisionText)
        self.presentItem(item)
        form = self._make_form(MeetingItemEditForm, item)
        self.assertIn('item_assembly', self._visible_field_names(form))
        self.request.form['form.widgets.item_assembly'] = u'Member 1, [[Member 2'
        self.assertEqual(self._field_errors(form, 'item_assembly'), [msg])
        self.request.form['form.widgets.item_assembly'] = u'Member 1, [[Member 2]]'
        self.assertEqual(self._field_errors(form, 'item_assembly'), [])
        self.request.form['form.widgets.item_assembly'] = u''
        self.assertEqual(self._field_errors(form, 'item_assembly'), [])

    def test_pm_EditForm_save_updates_local_roles_and_history(self):
        '''Saving the edit form updates the local roles of the item and adds
           the changed historized fields to the data changes history.'''
        cfg = self.meetingConfig
        cfg.historized_item_attributes = ('description', )
        cfg.record_item_history_states = (self._stateMappingFor('itemcreated'), )
        self._addPrincipalToGroup('pmCreator1', self.vendors_creators)
        self.changeUser('pmCreator1')
        item = self.create('MeetingItem', description='<p>Old description</p>')
        self.assertIn(self.developers_creators, item.__ac_local_roles__)
        form = self._make_form(MeetingItemEditForm, item)
        form.applyChanges({
            'proposing_group': self.vendors_uid,
            'description': RichTextValue(u'<p>New description</p>', 'text/html', 'text/x-html-safe')})
        self.assertEqual(item.getProposingGroup(), self.vendors_uid)
        self.assertIn(self.vendors_creators, item.__ac_local_roles__)
        self.assertNotIn(self.developers_creators, item.__ac_local_roles__)
        datachanges = getAdapter(item, IImioHistory, 'data_changes').getHistory()
        self.assertEqual(len(datachanges), 1)
        self.assertIn('description', datachanges[0]['changes'])

    def test_pm_EditForm_first_save_of_item_from_template(self):
        '''The first save of an item created from an item template completes
           its creation. Cancelling a later edit keeps the item.'''
        self.changeUser('pmCreator1')
        folder = self.getMeetingFolder()
        view = folder.restrictedTraverse('createitemfromtemplate')
        template = self.meetingConfig.getItemTemplates(filtered=True)[0].getObject()
        item = view.createItemFromTemplate(template.UID())
        self.assertTrue(item.checkCreationFlag())
        form = self._make_form(MeetingItemEditForm, item)
        form.applyChanges({})
        self.assertFalse(item.checkCreationFlag())
        item_id = item.getId()
        notify(EditCancelledEvent(item))
        self.assertIn(item_id, folder.objectIds())

    def test_pm_AddForm_add_completes_creation(self):
        '''An item template added with the add form is not in creation anymore
           and the form goes to the new item.'''
        self.changeUser('siteadmin')
        cfg = self.meetingConfig
        portal_type = cfg.getItemTypeName(configType='MeetingItemTemplate')
        form = MeetingItemAddForm(cfg.itemtemplates, self.request)
        form.portal_type = portal_type
        form.ti = getUtility(IDexterityFTI, name=portal_type)
        form.update()
        obj = form.createAndAdd({})
        template = cfg.itemtemplates._getOb(obj.getId())
        self.assertFalse(template.checkCreationFlag())
        self.assertTrue(form.nextURL().startswith(template.absolute_url()))

    def test_pm_FieldVisibilityTable_covers_all_AT_conditions(self):
        """Every field declared with an 'AT condition:' comment in
        content/meetingitem.py should have an entry in _FIELD_VISIBILITY."""
        import re
        from plonemeeting.core.content import meetingitem as mi_module
        with open(mi_module.__file__.replace('.pyc', '.py'), 'r') as f:
            src = f.read()
        # match: "# AT condition: ..." then non-blank lines then "name = (RichText|schema.)"
        pattern = re.compile(
            r"# AT condition:[^\n]*\n(?:[^\n]*\n){0,4}?\s*([a-z_][a-z0-9_]*)\s*=\s*"
            r"(?:RichText|schema\.)",
            re.MULTILINE,
        )
        conditional_fields = set(pattern.findall(src))
        # description has 'AT condition: always shown' which is unconditional
        conditional_fields.discard('description')
        missing = conditional_fields - set(_FIELD_VISIBILITY.keys())
        self.assertEqual(
            missing, set(),
            "Fields with AT conditions missing from _FIELD_VISIBILITY: {0}".format(
                sorted(missing)))


def test_suite():
    from plonemeeting.core.tests.PloneMeetingTestCase import makeSuite
    suite = unittest.TestSuite()
    suite.addTest(makeSuite(testForms, prefix='test_pm_'))
    return suite
