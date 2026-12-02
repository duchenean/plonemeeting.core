# -*- coding: utf-8 -*-
#
# File: testMeetingConfig.py
#
# GNU General Public License (GPL)
#

from __future__ import absolute_import, print_function

from AccessControl import Unauthorized
from collections import OrderedDict
from collective.behavior.talcondition.behavior import ITALCondition
from collective.behavior.talcondition.utils import evaluateExpressionFor
from collective.contact.plonegroup.utils import get_organization
from collective.contact.plonegroup.utils import get_plone_group_id
from collective.contact.plonegroup.utils import select_org_for_function
from collective.eeafaceted.collectionwidget.utils import _get_criterion
from collective.eeafaceted.collectionwidget.utils import _updateDefaultCollectionFor
from collective.eeafaceted.collectionwidget.utils import getCollectionLinkCriterion
from collective.iconifiedcategory.utils import _categorized_elements
from collective.iconifiedcategory.utils import get_category_object
from copy import deepcopy
from DateTime import DateTime
from datetime import datetime
from datetime import timedelta
from eea.facetednavigation.widgets.resultsperpage.widget import Widget as ResultsPerPageWidget
from ftw.labels.interfaces import ILabeling
from ftw.labels.interfaces import ILabelJar
from imio.actionspanel.interfaces import IContentDeletable
from imio.helpers.content import get_vocab
from imio.helpers.content import get_vocab_values
from imio.helpers.content import uuidToCatalogBrain
from imio.helpers.workflow import get_leading_transitions
from OFS.ObjectManager import BeforeDeleteException
from plone import api
from plone.dexterity.interfaces import IDexterityContent
from plone.locking.interfaces import ILockable
from Products.CMFCore.permissions import ModifyPortalContent
from Products.CMFCore.permissions import View
from Products.CMFCore.WorkflowCore import WorkflowException
from Products.CMFPlone.utils import safe_unicode
from plonemeeting.core.config import BUDGETIMPACTEDITORS_GROUP_SUFFIX
from plonemeeting.core.config import DEFAULT_ITEM_COLUMNS
from plonemeeting.core.config import DEFAULT_LIST_TYPES
from plonemeeting.core.config import DEFAULT_MEETING_COLUMNS
from plonemeeting.core.config import EXECUTE_EXPR_VALUE
from plonemeeting.core.config import ITEM_ICON_COLORS
from plonemeeting.core.config import ITEM_WF_STATE_ATTRS
from plonemeeting.core.config import ITEM_WF_TRANSITION_ATTRS
from plonemeeting.core.config import ITEMTEMPLATESMANAGERS_GROUP_SUFFIX
from plonemeeting.core.config import MEETING_REMOVE_MOG_WFA
from plonemeeting.core.config import MEETING_WF_STATE_ATTRS
from plonemeeting.core.config import MEETING_WF_TRANSITION_ATTRS
from plonemeeting.core.config import MEETINGMANAGERS_GROUP_SUFFIX
from plonemeeting.core.config import NO_TRIGGER_WF_TRANSITION_UNTIL
from plonemeeting.core.config import PMMessageFactory as _
from plonemeeting.core.config import READER_USECASES
from plonemeeting.core.config import TOOL_FOLDER_SEARCHES
from plonemeeting.core.config import WriteHarmlessConfig
from plonemeeting.core.config import WriteRiskyConfig
from plonemeeting.core.content.meeting import default_committees
from plonemeeting.core.content.meetingconfig import _at_to_dx
from plonemeeting.core.content.meetingconfig import IMeetingConfig
from plonemeeting.core.events import _itemAnnexTypes
from plonemeeting.core.interfaces import IConfigElement
from plonemeeting.core.config import DUPLICATE_SHORT_NAME
from plonemeeting.core.tests.PloneMeetingTestCase import DefaultData
from plonemeeting.core.tests.PloneMeetingTestCase import PloneMeetingTestCase
from plonemeeting.core.tests.PloneMeetingTestCase import pm_logger
from plonemeeting.core.utils import createOrUpdatePloneGroup
from plonemeeting.core.utils import get_permission_title
from plonemeeting.core.utils import sendMailIfRelevant
from plonemeeting.core.utils import translate_list
from z3c.form.interfaces import IValidator
from zope.component import getMultiAdapter
from zope.event import notify
from zope.i18n import translate
from zope.interface import Invalid
from zope.lifecycleevent import Attributes
from zope.lifecycleevent import ObjectModifiedEvent
from zope.schema import getFieldNames
from zope.schema import getFieldsInOrder


MC_GROUP_SUFFIXES = (
    BUDGETIMPACTEDITORS_GROUP_SUFFIX,
    'powerobservers',
    'restrictedpowerobservers',
    MEETINGMANAGERS_GROUP_SUFFIX,
    ITEMTEMPLATESMANAGERS_GROUP_SUFFIX)


class testMeetingConfig(PloneMeetingTestCase):
    '''Tests the MeetingConfig class methods.'''

    def test_pm_Validate_shortName(self):
        '''Test the MeetingConfig.shortName validate method.
           This validates that the shortName is unique across every MeetingConfigs.'''
        self.changeUser("siteadmin")
        cfg = self.meetingConfig
        cfg2Name = self.meetingConfig2.short_name
        # can validate it's own shortName
        self.assertFalse(cfg.validate_shortName(cfg.short_name))
        # can validate an unknown shortName
        self.assertFalse(cfg.validate_shortName('other-short-name'))
        self.assertEqual(cfg.validate_shortName(cfg2Name),
                         DUPLICATE_SHORT_NAME % cfg2Name)

    def test_pm_Validate_customAdvisersSameRowIdForDifferentRows(self):
        '''This validates that there can not be several rows having same 'row_id'.
           This could happen when creating MeetingConfig from an import_data.'''
        cfg = self.meetingConfig
        self.changeUser('siteadmin')
        # the validate method returns a translated message if the validation failed
        # wrong date format, should be YYYY/MM/DD
        customAdvisers = [
            {'row_id': 'unique_id_001',
             'org': self.vendors_uid,
             'gives_auto_advice_on': 'python:True',
             'for_item_created_from': '2012/01/01',
             'for_item_created_until': '',
             'gives_auto_advice_on_help_message': '',
             'delay': '',
             'delay_left_alert': '',
             'delay_label': '',
             'available_on': '',
             'is_linked_to_previous_row': '0', },
            {'row_id': 'unique_id_001',
             'org': self.vendors_uid,
             'gives_auto_advice_on': 'python:True',
             'for_item_created_from': '2012/01/01',
             'for_item_created_until': '',
             'gives_auto_advice_on_help_message': '',
             'delay': '',
             'delay_left_alert': '',
             'delay_label': '',
             'available_on': '',
             'is_linked_to_previous_row': '0', },
        ]
        same_row_ids_msg = translate('custom_adviser_can_not_use_same_row_id_for_different_rows',
                                     domain='PloneMeeting',
                                     context=self.portal.REQUEST)
        self.assertEqual(cfg.validate_customAdvisers(customAdvisers), same_row_ids_msg)
        # same if we have 3 times the same roid
        customAdvisers = [
            {'row_id': 'unique_id_001',
             'org': self.vendors_uid,
             'gives_auto_advice_on': 'python:True',
             'for_item_created_from': '2012/01/01',
             'for_item_created_until': '',
             'gives_auto_advice_on_help_message': '',
             'delay': '',
             'delay_left_alert': '',
             'delay_label': '',
             'available_on': '',
             'is_linked_to_previous_row': '0', },
            {'row_id': 'unique_id_001',
             'org': self.vendors_uid,
             'gives_auto_advice_on': 'python:True',
             'for_item_created_from': '2012/01/01',
             'for_item_created_until': '',
             'gives_auto_advice_on_help_message': '',
             'delay': '',
             'delay_left_alert': '',
             'delay_label': '',
             'available_on': '',
             'is_linked_to_previous_row': '0', },
            {'row_id': 'unique_id_001',
             'org': self.vendors_uid,
             'gives_auto_advice_on': 'python:True',
             'for_item_created_from': '2012/01/01',
             'for_item_created_until': '',
             'gives_auto_advice_on_help_message': '',
             'delay': '',
             'delay_left_alert': '',
             'delay_label': '',
             'available_on': '',
             'is_linked_to_previous_row': '0', }
        ]
        self.assertEqual(cfg.validate_customAdvisers(customAdvisers), same_row_ids_msg)

    def test_pm_Validate_customAdvisersEnoughData(self):
        '''Test the MeetingConfig.customAdvisers validate method.
           This validates that enough columns are filled, either the 'delay' or the
           'gives_auto_advice_on' column must be filled.'''
        cfg = self.meetingConfig
        self.changeUser('siteadmin')
        # the validate method returns a translated message if the validation failed
        # wrong date format, should be YYYY/MM/DD
        customAdvisers = [{'row_id': 'unique_id_123',
                           'org': self.vendors_uid,
                           # empty
                           'gives_auto_advice_on': '',
                           'for_item_created_from': '2012/01/01',
                           'for_item_created_until': '',
                           'gives_auto_advice_on_help_message': '',
                           # empty
                           'delay': '',
                           'delay_left_alert': '',
                           'delay_label': '',
                           'available_on': '',
                           'is_linked_to_previous_row': '0', }, ]
        org = get_organization(customAdvisers[0]['org'])
        empty_columns_msg = translate('custom_adviser_not_enough_columns_filled',
                                      domain='PloneMeeting',
                                      mapping={'groupName': org.get_full_title()},
                                      context=self.portal.REQUEST)
        self.assertTrue(cfg.validate_customAdvisers(customAdvisers) == empty_columns_msg)
        # if the 'delay' column is filled, it validates
        customAdvisers[0]['delay'] = '10'
        # validate returns nothing if validation was successful
        self.assertFalse(cfg.validate_customAdvisers(customAdvisers))
        # if the 'gives_auto_advice_on' column is filled, it validates
        customAdvisers[0]['gives_auto_advice_on'] = 'python:True'
        customAdvisers[0]['delay'] = ''
        # validate returns nothing if validation was successful
        self.assertFalse(cfg.validate_customAdvisers(customAdvisers))
        # if both columns are filled, it validated too obviously
        customAdvisers[0]['delay'] = '10'
        self.assertFalse(cfg.validate_customAdvisers(customAdvisers))
        # if a 'orderindex_' key with value 'template_row_marker' is found
        # it validates the row, it is the case when using the UI to manage the
        # DataGridField, this row is not saved
        # append something that should not validate
        customAdvisers.append({'row_id': '',
                               'org': self.vendors_uid,
                               # empty
                               'gives_auto_advice_on': '',
                               'for_item_created_from': '',
                               'for_item_created_until': '',
                               'gives_auto_advice_on_help_message': '',
                               # empty
                               'delay': '',
                               'delay_left_alert': '',
                               'delay_label': '',
                               'available_on': '',
                               'is_linked_to_previous_row': '0', },)
        # test that like that it does not validate
        self.assertTrue(cfg.validate_customAdvisers(customAdvisers) == empty_columns_msg)
        # but when a 'orderindex_' key with value 'template_row_marker' found, it validates
        customAdvisers[1]['orderindex_'] = 'template_row_marker'
        self.assertFalse(cfg.validate_customAdvisers(customAdvisers))

    def test_pm_Validate_customAdvisersDateColumns(self):
        '''Test the MeetingConfig.customAdvisers validate method.
           This validates dates of the 'for_item_created_from' and ''for_item_created_until' columns :
           dates are strings that need to respect following format 'YYYY/MM/DD'.'''
        cfg = self.meetingConfig
        self.changeUser('siteadmin')
        # the validate method returns a translated message if the validation failed
        # wrong date format, should be YYYY/MM/DD
        customAdvisers = [{'row_id': 'unique_id_123',
                           'org': self.vendors_uid,
                           'gives_auto_advice_on': '',
                           # wrong date format, should have been '2012/12/31'
                           'for_item_created_from': '2012/31/12',
                           'for_item_created_until': '',
                           'gives_auto_advice_on_help_message': '',
                           'delay': '10',
                           'delay_left_alert': '',
                           'delay_label': '',
                           'is_delay_calendar_days': '0',
                           'available_on': '',
                           'is_linked_to_previous_row': '0', }, ]
        org = get_organization(customAdvisers[0]['org'])
        wrong_date_msg = translate('custom_adviser_wrong_date_format',
                                   domain='PloneMeeting',
                                   mapping={'groupName': org.get_full_title()},
                                   context=self.portal.REQUEST)
        self.assertTrue(cfg.validate_customAdvisers(customAdvisers) == wrong_date_msg)
        # not a date, wrong format (YYYY/MM/DD) or extra blank are not valid dates
        wrong_dates = ['wrong', '2013/20/05', '2013/02/05 ', ]
        right_date = '2013/12/31'
        # if wrong syntax, it fails
        for wrong_date in wrong_dates:
            customAdvisers[0]['for_item_created_from'] = wrong_date
            self.assertTrue(cfg.validate_customAdvisers(customAdvisers) == wrong_date_msg)
            # set a right date for 'for_item_created_from' so we are sure that
            # validation fails because of 'for_item_created_until'
            customAdvisers[0]['for_item_created_from'] = right_date
            customAdvisers[0]['for_item_created_until'] = wrong_date
            self.assertTrue(cfg.validate_customAdvisers(customAdvisers) == wrong_date_msg)
        # with a valid date, then it works, set back 'for_item_created_until' to ''
        # his special behaviour will be tested later in this test
        customAdvisers[0]['for_item_created_until'] = ''
        # validate returns nothing if validation was successful
        self.assertFalse(cfg.validate_customAdvisers(customAdvisers))
        # 'for_item_create_until' date must be in the future
        customAdvisers[0]['for_item_created_until'] = '2010/12/31'
        self.assertTrue(cfg.validate_customAdvisers(customAdvisers) == wrong_date_msg)
        # with a future date, it validates ONLY if it is the first time the date
        # is defined, aka we can not change an already encoded 'for_item_created_until' date
        future_date = (DateTime() + 1).strftime('%Y/%m/%d')
        customAdvisers[0]['for_item_created_until'] = future_date
        self.assertFalse(cfg.validate_customAdvisers(customAdvisers))
        # as long as the rule is not used, we can still change it...
        # like another date in the past or back to ''
        self.meetingConfig.setCustomAdvisers(customAdvisers)
        other_future_date = (DateTime() + 2).strftime('%Y/%m/%d')
        customAdvisers[0]['for_item_created_until'] = other_future_date
        self.assertFalse(cfg.validate_customAdvisers(customAdvisers))
        self.meetingConfig.setCustomAdvisers(customAdvisers)
        customAdvisers[0]['for_item_created_until'] = ''
        self.assertFalse(cfg.validate_customAdvisers(customAdvisers))

    def test_pm_Validate_customAdvisersDelayColumn(self):
        '''Test the MeetingConfig.customAdvisers validate method.
           This validates delays of the 'delay' column : either field is empty or
           a delay is defined as a single digit value.
           If both 'delay' and 'delay_left_alert' are defined, make sure the value in 'delay'
           is higher or equals the value in 'delay_left_alert' and if a value is defined in 'delay_left_alert',
           then a value in the 'delay' column is required.'''
        cfg = self.meetingConfig
        self.changeUser('siteadmin')
        # the validate method returns a translated message if the validation failed
        # wrong format, should be empty or a digit
        customAdvisers = [{'row_id': 'unique_id_123',
                           'org': self.vendors_uid,
                           'gives_auto_advice_on': 'python:True',
                           'for_item_created_from': '2012/01/01',
                           'for_item_created_until': '',
                           'gives_auto_advice_on_help_message': '',
                           # wrong value
                           'delay': 'a',
                           'delay_left_alert': '',
                           'delay_label': '',
                           'available_on': '',
                           'is_linked_to_previous_row': '0', }, ]
        org = get_organization(customAdvisers[0]['org'])
        wrong_delay_msg = translate('custom_adviser_wrong_delay_format',
                                    domain='PloneMeeting',
                                    mapping={'groupName': org.get_full_title()},
                                    context=self.portal.REQUEST)
        self.assertTrue(cfg.validate_customAdvisers(customAdvisers) == wrong_delay_msg)
        # if wrong syntax, it fails
        customAdvisers[0]['delay'] = '10,5'
        self.assertTrue(cfg.validate_customAdvisers(customAdvisers) == wrong_delay_msg)
        # if extra blank, it fails
        customAdvisers[0]['delay'] = '10 '
        self.assertTrue(cfg.validate_customAdvisers(customAdvisers) == wrong_delay_msg)
        # if not integer, it fails
        customAdvisers[0]['delay'] = '10.5'
        self.assertTrue(cfg.validate_customAdvisers(customAdvisers) == wrong_delay_msg)
        # with a valid date, then it works
        # with a single delay value
        customAdvisers[0]['delay'] = '10'
        # validate returns nothing if validation was successful
        self.assertFalse(cfg.validate_customAdvisers(customAdvisers))
        # 'delay' must be higher or equals 'delay_left_alert'
        delay_higher_msg = translate('custom_adviser_delay_left_must_be_inferior_to_delay',
                                     domain='PloneMeeting',
                                     mapping={'groupName': org.get_full_title()},
                                     context=self.portal.REQUEST)
        customAdvisers[0]['delay_left_alert'] = '12'
        self.assertTrue(cfg.validate_customAdvisers(customAdvisers) == delay_higher_msg)
        # equals or higher is ok
        customAdvisers[0]['delay'] = '12'
        self.assertFalse(cfg.validate_customAdvisers(customAdvisers))
        customAdvisers[0]['delay'] = '15'
        self.assertFalse(cfg.validate_customAdvisers(customAdvisers))
        # if 'delay_alert_left' is defined, 'delay' must be as well
        delay_required_msg = translate('custom_adviser_no_delay_left_if_no_delay',
                                       domain='PloneMeeting',
                                       mapping={'groupName': org.get_full_title()},
                                       context=self.portal.REQUEST)
        customAdvisers[0]['delay'] = ''
        self.assertTrue(cfg.validate_customAdvisers(customAdvisers) == delay_required_msg)

    def test_pm_Validate_customAdvisersCanNotChangeUsedConfig(self):
        '''Test the MeetingConfig.customAdvisers validate method.
           This validates that if a configuration is already in use, logical data can
           not be changed anymore, only basic data can be changed.'''
        # create an item
        self.changeUser('pmCreator1')
        item = self.create('MeetingItem')
        # first check that we can edit an unused configuration
        self.changeUser('admin')
        cfg = self.meetingConfig
        originalCustomAdvisers = {'row_id': 'unique_id_123',
                                  'org': self.developers_uid,
                                  'gives_auto_advice_on': 'item/getBudgetRelated',
                                  'for_item_created_from': '2012/01/01',
                                  'for_item_created_until': '',
                                  'gives_auto_advice_on_help_message': 'Auto help message',
                                  'delay': '10',
                                  'delay_left_alert': '',
                                  'delay_label': 'Delay label',
                                  'is_delay_calendar_days': '0',
                                  'available_on': '',
                                  'is_linked_to_previous_row': '0', }
        # validate returns nothing if validation was successful
        self.assertFalse(cfg.validate_customAdvisers([originalCustomAdvisers, ]))
        # change everything including logical data
        now = datetime.now()
        changedCustomAdvisers = {'row_id': 'unique_id_123',
                                 'org': self.vendors_uid,
                                 'gives_auto_advice_on': 'not:item/getBudgetRelated',
                                 'for_item_created_from': '2013/01/01',
                                 'for_item_created_until': (now + timedelta(days=10)).strftime('%Y/%m/%d'),
                                 'gives_auto_advice_on_help_message': 'Auto help message changed',
                                 'delay': '20',
                                 'delay_left_alert': '',
                                 'delay_label': 'Delay label changed',
                                 'is_delay_calendar_days': '1',
                                 'available_on': '',
                                 'is_linked_to_previous_row': '0', }
        # validate returns nothing if validation was successful
        self.assertFalse(cfg.validate_customAdvisers([changedCustomAdvisers, ]))
        # now use the config
        # make advice givable when item is 'itemcreated'
        cfg.item_advice_states = ('itemcreated',)
        cfg.item_advice_edit_states = ('itemcreated',)
        cfg.setCustomAdvisers([originalCustomAdvisers, ])
        item.budget_related = True
        item._update_after_edit()
        # the automatic advice has been asked
        self.assertEqual(item.adviceIndex[self.developers_uid]['row_id'], 'unique_id_123')
        # current config is still valid
        self.assertFalse(cfg.validate_customAdvisers([originalCustomAdvisers, ]))
        # now we can not change a logical field, aka
        # 'group', 'gives_auto_advice_on', 'for_item_created_from' and 'delay'
        logical_fields_wrong_values_mapping = {
            'org': self.vendors_uid,
            'gives_auto_advice_on': 'not:item/getBudgetRelated',
            'for_item_created_from': '2000/01/01',
            'delay': '55', }
        savedOriginalCustomAdvisers = dict(originalCustomAdvisers)
        for field in logical_fields_wrong_values_mapping:
            originalCustomAdvisers[field] = logical_fields_wrong_values_mapping[field]
            # it does not validate, aka the validate method returns something
            self.assertTrue(cfg.validate_customAdvisers([originalCustomAdvisers, ]))
            originalCustomAdvisers = dict(savedOriginalCustomAdvisers)
        # now change a non logical field, then it still validates
        non_logical_fields_wrong_values_mapping = {
            'gives_auto_advice_on_help_message': 'New help message gives auto',
            'is_delay_calendar_days': '1',
            'delay_left_alert': '5',
            'delay_label': 'New delay label', }
        savedOriginalCustomAdvisers = dict(originalCustomAdvisers)
        for field in non_logical_fields_wrong_values_mapping:
            originalCustomAdvisers[field] = non_logical_fields_wrong_values_mapping[field]
            # it does validate
            self.assertFalse(cfg.validate_customAdvisers([originalCustomAdvisers, ]))
            originalCustomAdvisers = dict(savedOriginalCustomAdvisers)

        # special behaviour for field 'for_item_created_until' that can be set once
        # if it was empty, if a date was encoded and the rule is used, it can not be changed anymore
        # set a future date and try to change it
        future_date = (DateTime() + 1).strftime('%Y/%m/%d')
        originalCustomAdvisers['for_item_created_until'] = future_date
        self.assertFalse(cfg.validate_customAdvisers([originalCustomAdvisers, ]))
        cfg.setCustomAdvisers([originalCustomAdvisers, ])
        # now changing the encoded date would fail
        other_future_date = (DateTime() + 2).strftime('%Y/%m/%d')
        originalCustomAdvisers['for_item_created_until'] = other_future_date
        self.assertTrue(cfg.validate_customAdvisers([originalCustomAdvisers, ]))
        # it can not neither be set back to ''
        originalCustomAdvisers['for_item_created_until'] = ''
        self.assertTrue(cfg.validate_customAdvisers([originalCustomAdvisers, ]))

        # we can not remove an used row
        can_not_remove_msg = translate('custom_adviser_can_not_remove_used_row',
                                       domain='PloneMeeting',
                                       mapping={'item_url': item.absolute_url(),
                                                'adviser_group': 'Developers', },
                                       context=self.portal.REQUEST)
        self.assertEqual(cfg.validate_customAdvisers([]), can_not_remove_msg)

        # if the 'for_item_created_until' date was set, it validates if not changed
        # even if the 'for_item_created_until' is now past
        customAdvisersCreatedUntilSetAndPast = \
            {'row_id': 'unique_id_123',
             'org': self.vendors_uid,
             'gives_auto_advice_on': 'not:item/getBudgetRelated',
             'for_item_created_from': '2013/01/01',
             'for_item_created_until': '2013/01/15',
             'gives_auto_advice_on_help_message': 'Auto help message changed',
             'delay': '20',
             'delay_left_alert': '',
             'delay_label': 'Delay label changed',
             'is_delay_calendar_days': '0',
             'available_on': '',
             'is_linked_to_previous_row': '0', }
        cfg.setCustomAdvisers([customAdvisersCreatedUntilSetAndPast, ])
        self.assertFalse(cfg.validate_customAdvisers([customAdvisersCreatedUntilSetAndPast, ]))

        # the 'for_item_created_from' may be changed if it is not an 'auto' advice
        customAdvisersNotAutoChangedCreatedFrom = \
            {'row_id': 'unique_id_123',
             'org': self.vendors_uid,
             'gives_auto_advice_on': '',
             'for_item_created_from': '2013/01/01',
             'for_item_created_until': '2013/01/15',
             'gives_auto_advice_on_help_message': 'Auto help message changed',
             'delay': '20',
             'delay_left_alert': '',
             'delay_label': 'Delay label changed',
             'is_delay_calendar_days': '0',
             'available_on': '',
             'is_linked_to_previous_row': '0', }
        cfg.setCustomAdvisers([customAdvisersNotAutoChangedCreatedFrom, ])
        customAdvisersNotAutoChangedCreatedFrom['for_item_created_from'] = '2010/01/01'
        self.assertFalse(cfg.validate_customAdvisers([customAdvisersNotAutoChangedCreatedFrom, ]))
        # but can not be changed for an "auto" adviser
        customAdvisersNotAutoChangedCreatedFrom['gives_auto_advice_on'] = 'python: True'
        cfg.setCustomAdvisers([customAdvisersNotAutoChangedCreatedFrom, ])
        customAdvisersNotAutoChangedCreatedFrom['for_item_created_from'] = '2009/01/01'
        # does not validate
        self.assertTrue(cfg.validate_customAdvisers([customAdvisersNotAutoChangedCreatedFrom, ]))

    def test_pm_Validate_customAdvisersDelayAwareConfigRemovableIfNotUsed(self):
        '''Test the MeetingConfig.customAdvisers validate method.'''
        # first check that we can edit an unused configuration
        self.changeUser('admin')
        cfg = self.meetingConfig
        customAdvisers = {'row_id': 'unique_id_123',
                          'org': self.developers_uid,
                          'gives_auto_advice_on': '',
                          'for_item_created_from': '2012/01/01',
                          'for_item_created_until': '',
                          'gives_auto_advice_on_help_message': 'Help message',
                          'delay': '10',
                          'delay_left_alert': '',
                          'delay_label': 'Delay label',
                          'available_on': '',
                          'is_linked_to_previous_row': '0', }
        # validate returns nothing if validation was successful
        self.assertFalse(cfg.validate_customAdvisers([customAdvisers, ]))
        cfg.setCustomAdvisers([customAdvisers])

        # create an item
        self.changeUser('pmCreator1')
        item = self.create(
            'MeetingItem',
            optionalAdvisers=['{0}__rowid__unique_id_123'.format(self.developers_uid)])
        # can not remove configuration
        self.assertTrue(cfg.validate_customAdvisers([]))
        item.optional_advisers = []
        item._update_after_edit()
        # now may be removed
        self.assertFalse(cfg.validate_customAdvisers([]))

    def test_pm_Validate_customAdvisersAvailableOn(self):
        '''Test the MeetingConfig.customAdvisers validate method.
           This validates that available_on can only be used if nothing is defined
           in the 'gives_auto_advice_on' column.'''
        cfg = self.meetingConfig
        self.changeUser('siteadmin')
        # the validate method returns a translated message if the validation failed
        # wrong date format, should be YYYY/MM/DD
        customAdvisers = [{'row_id': 'unique_id_123',
                           'org': self.vendors_uid,
                           # empty
                           'gives_auto_advice_on': 'python: item.budget_related',
                           'for_item_created_from': '2012/01/01',
                           'for_item_created_until': '',
                           'gives_auto_advice_on_help_message': '',
                           'delay': '10',
                           'delay_left_alert': '',
                           'delay_label': '',
                           'is_delay_calendar_days': '0',
                           'available_on': 'python: item.item_is_signed',
                           'is_linked_to_previous_row': '0', }, ]
        org = get_organization(customAdvisers[0]['org'])
        available_on_msg = translate('custom_adviser_can_not_available_on_and_gives_auto_advice_on',
                                     domain='PloneMeeting',
                                     mapping={'groupName': org.get_full_title()},
                                     context=self.portal.REQUEST)
        self.assertTrue(cfg.validate_customAdvisers(customAdvisers) == available_on_msg)
        # available_on can be filled if nothing is defined in the 'gives_auto_advice_on'
        customAdvisers[0]['gives_auto_advice_on'] = ''
        # validate returns nothing if validation was successful
        self.assertFalse(cfg.validate_customAdvisers(customAdvisers))

        # 'available_on' may be changed even if advice is in use
        cfg.setCustomAdvisers(customAdvisers)
        self.changeUser('pmCreator1')
        item = self.create('MeetingItem')
        item.optional_advisers = ('{0}__rowid__unique_id_123'.format(self.vendors_uid), )
        item._update_after_edit()
        customAdvisers[0]['available_on'] = ''
        self.assertFalse(cfg.validate_customAdvisers(customAdvisers))

    def test_pm_Validate_customAdvisersIsLinkedToPreviousRowDelayAware(self):
        '''Test the MeetingConfig.customAdvisers validate method.
           This validates the 'is_linked_to_previous_row' row regarding :
           - first row can not be linked to previous row...;
           - can not be set on a row that is not delay-aware;
           - can not be set if linked row is not delay-aware;
           - can not be set if linked row is for another group;
           - can be changed if row is not in use.'''
        cfg = self.meetingConfig
        self.changeUser('siteadmin')
        # the validate method returns a translated message if the validation failed
        customAdvisers = [{'row_id': 'unique_id_123',
                           'org': self.vendors_uid,
                           'gives_auto_advice_on': 'python:True',
                           'for_item_created_from': '2012/12/31',
                           'for_item_created_until': '',
                           'gives_auto_advice_on_help_message': '',
                           'delay': '',
                           'delay_left_alert': '',
                           'delay_label': '',
                           'is_delay_calendar_days': '0',
                           'available_on': '',
                           'is_linked_to_previous_row': '0', }, ]
        org = get_organization(customAdvisers[0]['org'])

        # check that 'is_linked_to_previous_row'
        # can not be set on the first row
        first_row_msg = translate(
            'custom_adviser_first_row_can_not_be_linked_to_previous',
            domain='PloneMeeting',
            mapping={'groupName': org.get_full_title()},
            context=self.portal.REQUEST)
        customAdvisers[0]['is_linked_to_previous_row'] = '1'
        self.assertEqual(cfg.validate_customAdvisers(customAdvisers), first_row_msg)
        customAdvisers[0]['is_linked_to_previous_row'] = '0'

        # check that 'is_linked_to_previous_row'
        # can only be set on a delay-aware row
        customAdvisers.append({'row_id': 'unique_id_456',
                               'org': self.vendors_uid,
                               'gives_auto_advice_on': 'python:True',
                               'for_item_created_from': '2012/12/31',
                               'for_item_created_until': '',
                               'gives_auto_advice_on_help_message': '',
                               'delay': '',
                               'delay_left_alert': '',
                               'delay_label': '',
                               'is_delay_calendar_days': '0',
                               'available_on': '',
                               'is_linked_to_previous_row': '1'})

        # check that 'is_linked_to_previous_row'
        # can only be set on a row that is actually a delay-aware row
        row_not_delay_aware_msg = translate(
            'custom_adviser_is_linked_to_previous_row_with_non_delay_aware_adviser',
            domain='PloneMeeting',
            mapping={'groupName': org.get_full_title()},
            context=self.portal.REQUEST)
        self.assertEqual(cfg.validate_customAdvisers(customAdvisers), row_not_delay_aware_msg)

        # check that 'is_linked_to_previous_row'
        # can only be set if previous row is also a delay-aware row
        # make second row a delay aware row, first row is not delay aware
        customAdvisers[1]['delay'] = '5'
        self.assertTrue(customAdvisers[0]['delay'] == '')
        previous_row_not_delay_aware_msg = translate(
            'custom_adviser_is_linked_to_previous_row_with_non_delay_aware_adviser_previous_row',
            domain='PloneMeeting',
            mapping={'groupName': org.get_full_title()},
            context=self.portal.REQUEST)
        self.assertEqual(cfg.validate_customAdvisers(customAdvisers), previous_row_not_delay_aware_msg)

        # check that if previous row use another group, it does not validate
        # make first row a delay-aware advice, then change group
        customAdvisers[0]['delay'] = '10'
        customAdvisers[0]['org'] = self.developers_uid
        self.assertTrue(not customAdvisers[0]['org'] == customAdvisers[1]['org'])
        previous_row_not_same_group_msg = translate(
            'custom_adviser_can_not_is_linked_to_previous_row_with_other_group',
            domain='PloneMeeting',
            mapping={'groupName': org.get_full_title()},
            context=self.portal.REQUEST)
        self.assertEqual(cfg.validate_customAdvisers(customAdvisers), previous_row_not_same_group_msg)

        # check that 'is_linked_to_previous_row' value can be changed
        # while NOT already in use by created items
        customAdvisers = [{'row_id': 'unique_id_123',
                           'org': self.vendors_uid,
                           'gives_auto_advice_on': '',
                           'for_item_created_from': '2012/12/31',
                           'for_item_created_until': '',
                           'gives_auto_advice_on_help_message': '',
                           'delay': '5',
                           'delay_left_alert': '2',
                           'delay_label': '',
                           'is_delay_calendar_days': '0',
                           'available_on': '',
                           'is_linked_to_previous_row': '0', },
                          {'row_id': 'unique_id_456',
                           'org': self.vendors_uid,
                           'gives_auto_advice_on': '',
                           'for_item_created_from': '2012/12/31',
                           'for_item_created_until': '',
                           'gives_auto_advice_on_help_message': '',
                           'delay': '10',
                           'delay_left_alert': '4',
                           'delay_label': '',
                           'is_delay_calendar_days': '0',
                           'available_on': '',
                           'is_linked_to_previous_row': '1'},
                          {'row_id': 'unique_id_789',
                           'org': self.vendors_uid,
                           'gives_auto_advice_on': '',
                           'for_item_created_from': '2012/12/31',
                           'for_item_created_until': '',
                           'gives_auto_advice_on_help_message': '',
                           'delay': '20',
                           'delay_left_alert': '4',
                           'delay_label': '',
                           'is_delay_calendar_days': '0',
                           'available_on': '',
                           'is_linked_to_previous_row': '1'}]
        cfg.setCustomAdvisers(customAdvisers)
        # change 'is_linked_to_previous_row' of second row to ''
        customAdvisers[1]['is_linked_to_previous_row'] = '0'
        # validate returns nothing if validation was successful
        self.assertFalse(cfg.validate_customAdvisers(customAdvisers))
        customAdvisers[2]['is_linked_to_previous_row'] = '1'
        customAdvisers[1]['is_linked_to_previous_row'] = '0'
        self.assertFalse(cfg.validate_customAdvisers(customAdvisers))

        # we can change row positions, no problem
        customAdvisers[1], customAdvisers[2] = customAdvisers[2], customAdvisers[1]
        self.assertTrue(customAdvisers[1]['row_id'] == 'unique_id_789')
        self.assertTrue(customAdvisers[2]['row_id'] == 'unique_id_456')
        self.assertFalse(cfg.validate_customAdvisers(customAdvisers))

    def test_pm_Validate_customAdvisersIsLinkedToPreviousRowIsUsed(self):
        '''Test the MeetingConfig.customAdvisers validate method.
           This validates the 'is_linked_to_previous_row' row when it is in use.'''
        cfg = self.meetingConfig
        customAdvisers = [{'row_id': 'unique_id_123',
                           'org': self.vendors_uid,
                           'gives_auto_advice_on': '',
                           'for_item_created_from': '2012/12/31',
                           'for_item_created_until': '',
                           'gives_auto_advice_on_help_message': '',
                           'delay': '5',
                           'delay_left_alert': '2',
                           'delay_label': '',
                           'is_delay_calendar_days': '0',
                           'available_on': '',
                           'is_linked_to_previous_row': '0', },
                          {'row_id': 'unique_id_456',
                           'org': self.vendors_uid,
                           'gives_auto_advice_on': '',
                           'for_item_created_from': '2012/12/31',
                           'for_item_created_until': '',
                           'gives_auto_advice_on_help_message': '',
                           'delay': '10',
                           'delay_left_alert': '4',
                           'delay_label': '',
                           'is_delay_calendar_days': '0',
                           'available_on': '',
                           'is_linked_to_previous_row': '1'},
                          {'row_id': 'unique_id_789',
                           'org': self.vendors_uid,
                           'gives_auto_advice_on': '',
                           'for_item_created_from': '2012/12/31',
                           'for_item_created_until': '',
                           'gives_auto_advice_on_help_message': '',
                           'delay': '20',
                           'delay_left_alert': '4',
                           'delay_label': '',
                           'is_delay_calendar_days': '0',
                           'available_on': '',
                           'is_linked_to_previous_row': '1'},
                          {'row_id': 'unique_id_1011',
                           'org': self.vendors_uid,
                           'gives_auto_advice_on': '',
                           'for_item_created_from': '2012/12/31',
                           'for_item_created_until': '',
                           'gives_auto_advice_on_help_message': '',
                           'delay': '30',
                           'delay_left_alert': '4',
                           'delay_label': '',
                           'is_delay_calendar_days': '0',
                           'available_on': '',
                           'is_linked_to_previous_row': '1'}]
        cfg.setCustomAdvisers(customAdvisers)
        # for now stored data are ok
        self.assertFalse(cfg.validate_customAdvisers(cfg.custom_advisers))
        # create an item and ask advice relative to second row, row_id 'unique_id_456'
        self.changeUser('pmCreator1')
        item = self.create('MeetingItem')
        item.optional_advisers = ('{0}__rowid__unique_id_456'.format(self.vendors_uid), )
        # 'is_linked_to_previous_row' can be changed if the row is used as optional adviser
        customAdvisers[1]['is_linked_to_previous_row'] = '0'
        self.assertFalse(cfg.validate_customAdvisers(cfg.custom_advisers))
        customAdvisers[1]['is_linked_to_previous_row'] = '1'
        # an element of the chain of rows linked together can be changed
        # as the advice is used as optional advice
        customAdvisers[2]['is_linked_to_previous_row'] = '0'
        self.assertFalse(cfg.validate_customAdvisers(cfg.custom_advisers))
        customAdvisers[2]['is_linked_to_previous_row'] = '1'

        # 'is_linked_to_previous_row' can not be changed
        # when used as an automatic adviser because this is the only link
        # when updating advices
        item.optional_advisers = ()
        customAdvisers[2]['gives_auto_advice_on'] = 'python:True'
        cfg.setCustomAdvisers(customAdvisers)
        item._update_after_edit()
        # advice linked to second row is asked
        self.assertTrue(item.adviceIndex[self.vendors_uid]['row_id'] == customAdvisers[2]['row_id'])
        # current config still does validate correctly
        self.assertFalse(cfg.validate_customAdvisers(cfg.custom_advisers))

        # disable the second row 'is_linked_to_previous_row' will
        # "break" the chain of linked elements, it is not permitted if
        # one of the element of the chain is in use
        customAdvisers[1]['is_linked_to_previous_row'] = '0'
        isolated_row_msg = translate(
            'custom_adviser_can_not_change_is_linked_to_previous_row_isolating_used_rows',
            domain='PloneMeeting',
            mapping={'item_url': item.absolute_url(),
                     'adviser_group': 'Vendors'},
            context=self.portal.REQUEST)
        # we need to invalidate ram.cache of _findLinkedRowsFor
        notify(ObjectModifiedEvent(cfg))
        self.assertEqual(cfg.validate_customAdvisers(customAdvisers), isolated_row_msg)
        customAdvisers[1]['is_linked_to_previous_row'] = '1'

        # now it will not be possible anymore to change value, position of any element
        # of the chain of linked rows thru 'is_linked_to_previous_row'
        customAdvisers[2]['is_linked_to_previous_row'] = '0'
        changed_used_row_msg = translate('custom_adviser_can_not_edit_used_row',
                                         domain='PloneMeeting',
                                         mapping={'item_url': item.absolute_url(),
                                                  'adviser_group': 'Vendors',
                                                  'column_old_data': '1',
                                                  'column_name': 'Is linked to previous row?'},
                                         context=self.portal.REQUEST)
        self.assertEqual(cfg.validate_customAdvisers(customAdvisers), changed_used_row_msg)
        customAdvisers[2]['is_linked_to_previous_row'] = '1'
        # change position of second and third rows
        customAdvisers[1], customAdvisers[2] = customAdvisers[2], customAdvisers[1]
        self.assertTrue(customAdvisers[1]['row_id'] == 'unique_id_789')
        self.assertTrue(customAdvisers[2]['row_id'] == 'unique_id_456')
        changed_row_pos_msg = translate('custom_adviser_can_not_change_row_order_of_used_row_linked_to_previous',
                                        domain='PloneMeeting',
                                        mapping={'item_url': item.absolute_url(),
                                                 'adviser_group': 'Vendors'},
                                        context=self.portal.REQUEST)
        self.assertEqual(cfg.validate_customAdvisers(customAdvisers), changed_row_pos_msg)
        # recover right order
        customAdvisers[1], customAdvisers[2] = customAdvisers[2], customAdvisers[1]

        # can not delete used or chained row
        # delete second row (unused but in the chain)
        secondRow = customAdvisers.pop(1)
        # while removing a row in a chain, it consider first that the chain was changed
        self.assertEqual(cfg.validate_customAdvisers(customAdvisers), changed_row_pos_msg)
        customAdvisers.insert(1, secondRow)
        # delete third row (used)
        thirdRow = customAdvisers.pop(2)
        can_not_remove_msg = translate('custom_adviser_can_not_remove_used_row',
                                       domain='PloneMeeting',
                                       mapping={'item_url': item.absolute_url(),
                                                'adviser_group': 'Vendors', },
                                       context=self.portal.REQUEST)
        self.assertEqual(cfg.validate_customAdvisers(customAdvisers), can_not_remove_msg)
        customAdvisers.insert(2, thirdRow)
        # we can remove the before last row, chained but unused
        customAdvisers.pop(3)
        cfg.setCustomAdvisers(customAdvisers)
        self.assertFalse(cfg.validate_customAdvisers(cfg.custom_advisers))

        # check that a non delay aware auto asked row may not be removed when used
        extra_row = {'row_id': 'unique_id_1213',
                     'org': self.developers_uid,
                     'gives_auto_advice_on': 'python: True',
                     'for_item_created_from': '2012/12/31',
                     'for_item_created_until': '',
                     'gives_auto_advice_on_help_message': '',
                     'delay': '',
                     'delay_left_alert': '',
                     'delay_label': '',
                     'is_delay_calendar_days': '0',
                     'available_on': '',
                     'is_linked_to_previous_row': '0'}
        customAdvisers.insert(99, extra_row)
        cfg.setCustomAdvisers(customAdvisers)
        item._update_after_edit()
        self.assertTrue(item.adviceIndex[self.developers_uid]['row_id'] == customAdvisers[-1]['row_id'])
        customAdvisers.pop(-1)
        can_not_remove_msg = translate('custom_adviser_can_not_remove_used_row',
                                       domain='PloneMeeting',
                                       mapping={'item_url': item.absolute_url(),
                                                'adviser_group': 'Developers', },
                                       context=self.portal.REQUEST)
        self.assertEqual(cfg.validate_customAdvisers(customAdvisers), can_not_remove_msg)

    def test_pm_Validate_insertingMethodsOnAddItem(self):
        '''Test the MeetingConfig.insertingMethodsOnAddItem validation.
           We will test that :
           - if 'at_the_end' is selected, no other is selected;
           - the same inserting method is not selected twice;
           - if categories are not used, we can not select the 'on_categories' method;
           - fi the 'to_discuss' field is not used, we can not select the 'on_to_discuss' method.'''
        cfg = self.meetingConfig
        cfg.used_item_attributes = ('poll_type', 'to_discuss', 'privacy')
        # first test when using 'at_the_end' and something else
        at_the_end_error_msg = translate('inserting_methods_at_the_end_not_alone_error',
                                         domain='PloneMeeting',
                                         context=self.request)
        values = ({'insertingMethod': 'at_the_end',
                   'reverse': '0'},
                  {'insertingMethod': 'on_proposing_groups',
                   'reverse': '0'}, )
        self.assertTrue(cfg.validate_insertingMethodsOnAddItem(values) == at_the_end_error_msg)

        # test when using several times same inserting method
        several_times_error_msg = translate('inserting_methods_can_not_select_several_times_same_method_error',
                                            domain='PloneMeeting',
                                            context=self.request)
        values = ({'insertingMethod': 'on_proposing_groups',
                   'reverse': '0'},
                  {'insertingMethod': 'on_proposing_groups',
                   'reverse': '0'}, )
        self.assertTrue(cfg.validate_insertingMethodsOnAddItem(values) == several_times_error_msg)

        # test when selecting 'on_categories' without using categories
        not_using_categories_error_msg = translate('inserting_methods_not_using_categories_error',
                                                   domain='PloneMeeting',
                                                   context=self.request)
        values = ({'insertingMethod': 'on_categories',
                   'reverse': '0'}, )
        self.assertFalse('category' in cfg.used_item_attributes)
        self.assertTrue(cfg.validate_insertingMethodsOnAddItem(values) == not_using_categories_error_msg)
        # check on using categories is made on presence of 'category' in 'usedItemAttributes'
        # in the values of the form, or if not given, on the value defined on the MeetingConfig object
        self._enableField('category')
        # this time it validates
        self.assertFalse(cfg.validate_insertingMethodsOnAddItem(values))
        # except if we just redefined it, aka 'category' not in 'used_item_attributes' of the values of the form
        used_item_attrs = list(cfg.used_item_attributes)
        used_item_attrs.remove('category')
        data = {'used_item_attributes': used_item_attrs}
        self.assertTrue(cfg.validate_insertingMethodsOnAddItem(values, data) == not_using_categories_error_msg)
        data = {'used_item_attributes': cfg.used_item_attributes}
        # this time it validates as redefining it to using category
        self.assertFalse(cfg.validate_insertingMethodsOnAddItem(values, data))

        # test when selecting 'on_poll_type' without using the 'poll_type' field
        inserting_methods_not_using_poll_type_error_msg = \
            translate('inserting_methods_not_using_poll_type_error',
                      domain='PloneMeeting',
                      context=self.request)
        values = ({'insertingMethod': 'on_poll_type',
                   'reverse': '0'}, )
        self._enableField('poll_type')
        data = None
        # it validates
        self.assertFalse(cfg.validate_insertingMethodsOnAddItem(values, data))
        # check on using 'poll_type' is made on presence of 'poll_type' in 'usedItemAttributes' in the
        # values of the form, or if not given, on the value defined on the MeetingConfig object
        # unselect 'poll_type', validation fails
        usedItemAttrsWithoutPollType = list(cfg.used_item_attributes)
        usedItemAttrsWithoutPollType.remove('poll_type')
        self._enableField('poll_type', enable=False)
        self.assertEqual(cfg.validate_insertingMethodsOnAddItem(values, data),
                         inserting_methods_not_using_poll_type_error_msg)
        # it validates with 'used_item_attributes' in the values of the form
        # and 'poll_type' in the 'usedItemAttributes', if not it fails...
        data = {'used_item_attributes': usedItemAttrsWithoutPollType}
        self.assertEqual(cfg.validate_insertingMethodsOnAddItem(values, data),
                         inserting_methods_not_using_poll_type_error_msg)
        # but validates if 'poll_type' in 'used_item_attributes' of the values of the form
        data = {'used_item_attributes': usedItemAttrsWithoutPollType + ['poll_type', ]}
        self.assertFalse(cfg.validate_insertingMethodsOnAddItem(values, data))

        # test when selecting 'on_to_discuss' without using the 'to_discuss' field
        inserting_methods_not_using_to_discuss_error_msg = \
            translate('inserting_methods_not_using_to_discuss_error',
                      domain='PloneMeeting',
                      context=self.request)
        values = ({'insertingMethod': 'on_to_discuss',
                   'reverse': '0'}, )
        self.assertTrue('to_discuss' in cfg.used_item_attributes)
        # it validates
        self.assertFalse(cfg.validate_insertingMethodsOnAddItem(values, data))
        # check on using 'to_discuss' is made on presence of 'to_discuss' in 'usedItemAttributes' in the
        # values of the form, or if not given, on the value defined on the MeetingConfig object
        # unselect 'to_discuss', validation fails
        usedItemAttrsWithoutToDiscuss = list(cfg.used_item_attributes)
        usedItemAttrsWithoutToDiscuss.remove('to_discuss')
        cfg.used_item_attributes = usedItemAttrsWithoutToDiscuss
        data = {'used_item_attributes': ()}
        self.assertEqual(cfg.validate_insertingMethodsOnAddItem(values, data),
                         inserting_methods_not_using_to_discuss_error_msg)
        # it validates with 'used_item_attributes' in the values of the form
        # and 'to_discuss' in the 'usedItemAttributes', if not it fails...
        data = {'used_item_attributes': usedItemAttrsWithoutToDiscuss}
        self.assertEqual(cfg.validate_insertingMethodsOnAddItem(values, data),
                         inserting_methods_not_using_to_discuss_error_msg)
        # but validates if 'to_discuss' in 'used_item_attributes' of the values of the form
        data = {'used_item_attributes': usedItemAttrsWithoutToDiscuss + ['to_discuss', ]}
        self.assertFalse(cfg.validate_insertingMethodsOnAddItem(values, data))

        # test when selecting 'on_privacy' without using the 'privacy' field
        inserting_methods_not_using_privacy_error_msg = \
            translate('inserting_methods_not_using_privacy_error',
                      domain='PloneMeeting',
                      context=self.request)
        values = ({'insertingMethod': 'on_privacy',
                   'reverse': '0'}, )
        self.assertTrue('privacy' in cfg.used_item_attributes)
        # it validates
        self.assertFalse(cfg.validate_insertingMethodsOnAddItem(values, data))
        # check on using 'privacy' is made on presence of 'privacy' in 'usedItemAttributes' in the
        # values of the form, or if not given, on the value defined on the MeetingConfig object
        # unselect 'privacy', validation fails
        usedItemAttrsWithoutPrivacy = list(cfg.used_item_attributes)
        usedItemAttrsWithoutPrivacy.remove('privacy')
        cfg.used_item_attributes = usedItemAttrsWithoutPrivacy
        data = {'used_item_attributes': ()}
        self.assertEqual(cfg.validate_insertingMethodsOnAddItem(values, data),
                         inserting_methods_not_using_privacy_error_msg)
        # it validates with 'used_item_attributes' in the values of the form
        # and 'privacy' in the 'usedItemAttributes', if not it fails...
        data = {'used_item_attributes': usedItemAttrsWithoutPrivacy}
        self.assertEqual(cfg.validate_insertingMethodsOnAddItem(values, data),
                         inserting_methods_not_using_privacy_error_msg)
        # but validates if 'privacy' in 'used_item_attributes' of the values of the form
        data = {'used_item_attributes': usedItemAttrsWithoutToDiscuss + ['privacy', ]}
        self.assertFalse(cfg.validate_insertingMethodsOnAddItem(values, data))

        # 'on_privacy' may not be used with 'reverse'
        values = ({'insertingMethod': 'on_privacy',
                   'reverse': '1'}, )
        inserting_methods_on_privacy_reverse_error_msg = \
            translate('inserting_methods_on_privacy_reverse_error',
                      domain='PloneMeeting',
                      context=self.request)
        self.assertEqual(cfg.validate_insertingMethodsOnAddItem(values, data),
                         inserting_methods_on_privacy_reverse_error_msg)

        # if we have a 'orderindex_' key with value 'template_row_marker'
        # it validates, it is the case when using DataGridField in the UI
        # here it works even if 'at_the_end' is used together with 'on_to_discuss'
        # as the 'at_the_end' value has the 'orderindex_' key
        values = ({'insertingMethod': 'on_privacy',
                   'reverse': '0'},
                  {'insertingMethod': 'at_the_end',
                   'orderindex_': 'template_row_marker',
                   'reverse': '0'})
        self.assertFalse(cfg.validate_insertingMethodsOnAddItem(values, data))

    def test_pm_Validate_meetingConfigsToCloneTo(self):
        '''Test the MeetingConfig.meetingConfigsToCloneTo validation.
           We will test that :
           - same config to clone to is not selected several times;
           - the same inserting method is not selected twice;
           - if transition selected does not correspond to the WF used by the meeting config to clone to;
           - an icon is mandatory when cloning to another config, if the icon is not found, it will not validate.'''
        cfg = self.meetingConfig
        cfg2Id = self.meetingConfig2.getId()
        # define nothing, it validates
        self.assertFalse(cfg.validate_meetingConfigsToCloneTo([]))

        # check that we can not select several times same meeting config to clone to
        values = ({'meeting_config': '%s' % cfg2Id,
                   'trigger_workflow_transitions_until': NO_TRIGGER_WF_TRANSITION_UNTIL},
                  {'meeting_config': '%s' % cfg2Id,
                   'trigger_workflow_transitions_until': NO_TRIGGER_WF_TRANSITION_UNTIL})
        two_rows_error_msg = translate(
            msgid='can_not_define_two_rows_for_same_meeting_config',
            domain='PloneMeeting',
            context=self.request)
        self.assertEqual(cfg.validate_meetingConfigsToCloneTo(values),
                         two_rows_error_msg)

        # check that value selected in 'trigger_workflow_transitions_until' correspond
        # to a value of the wf used for the corresponding selected 'meeting_config'
        values = ({'meeting_config': '%s' % cfg2Id,
                   'trigger_workflow_transitions_until': 'wrong-config-id.a_wf_transition'},)
        wrong_wf_transition_error_msg = translate(
            msgid='transition_not_from_selected_meeting_config',
            domain='PloneMeeting',
            context=self.request)
        self.assertEqual(cfg.validate_meetingConfigsToCloneTo(values),
                         wrong_wf_transition_error_msg)

        # unknown meetingConfig id, this is possible when creating MeetingConfig from a import_data
        values = ({'meeting_config': 'unknown',
                   'trigger_workflow_transitions_until': NO_TRIGGER_WF_TRANSITION_UNTIL},)
        unknown_error_msg = translate(
            msgid='unknown_meeting_config_id',
            mapping={'meeting_config_id': 'unknown'},
            domain='PloneMeeting',
            context=self.request)
        self.assertEqual(cfg.validate_meetingConfigsToCloneTo(values),
                         unknown_error_msg)

        # if a key 'orderindex_' with value 'template_row_marker' is found, the row is ignored
        values = ({'meeting_config': '%s' % cfg2Id,
                   'trigger_workflow_transitions_until': 'wrong-config-id.a_wf_transition',
                   'orderindex_': 'template_row_marker'},)
        self.assertFalse(cfg.validate_meetingConfigsToCloneTo(values))

        # with a right configuration, it works
        values = ({'meeting_config': '%s' % cfg2Id,
                   'trigger_workflow_transitions_until': '%s.present' % cfg2Id},)
        self.assertFalse(cfg.validate_meetingConfigsToCloneTo(values))

    def test_pm_Validate_listTypes(self):
        '''Test the MeetingConfig.listTypes validation.'''
        cfg = self.meetingConfig

        # default listTypes must be present
        values = list(DEFAULT_LIST_TYPES)
        # validates
        self.assertFalse(cfg.validate_listTypes(values))
        values.remove(DEFAULT_LIST_TYPES[0])
        missing_default_msg = _('error_list_types_missing_default')
        self.assertEqual(cfg.validate_listTypes(values), missing_default_msg)

        # used one may not be removed
        values = list(DEFAULT_LIST_TYPES)
        valuesWithExtra = list(values)
        valuesWithExtra.append({'identifier': 'extra',
                                'label': 'Extra'})
        self.assertFalse(cfg.validate_listTypes(valuesWithExtra))
        cfg.list_types = valuesWithExtra
        self.changeUser('pmManager')
        item = self.create('MeetingItem')
        item.list_type = 'extra'
        item.reindexObject()
        already_used_msg = _('error_list_types_identifier_removed_already_used',
                             mapping={'url': item.absolute_url()})
        self.assertEqual(cfg.validate_listTypes(values), already_used_msg)
        self.assertFalse(cfg.validate_listTypes(valuesWithExtra))
        # if no more used, removeable
        self.portal.restrictedTraverse('@@delete_givenuid')(item.UID())
        self.changeUser('siteadmin')
        self.assertFalse(cfg.validate_listTypes(values))
        self.assertFalse(cfg.validate_listTypes(valuesWithExtra))

        # wrong format for identifier
        valuesWithWrongFormat = list(values)
        valuesWithWrongFormat.append({'identifier': 'extra wrong',
                                      'label': 'Extra wrong'})
        wrong_format_msg = _('error_list_types_wrong_identifier_format')
        self.assertEqual(cfg.validate_listTypes(valuesWithWrongFormat), wrong_format_msg)

        # already used identifier
        valuesWithDouble = list(values)
        valuesWithDouble.append(values[0])
        double_msg = _('error_list_types_same_identifier')
        self.assertEqual(cfg.validate_listTypes(valuesWithDouble), double_msg)
        self.assertFalse(cfg.validate_listTypes(values))

    def test_pm_Validate_onMeetingTransitionItemActionToExecute(self):
        '''If a tal_expression is provided, item_action
           must be EXECUTE_EXPR_VALUE and the other way round.'''
        cfg = self.meetingConfig
        self.changeUser('siteadmin')
        tal_expr_error_msg = _('on_meeting_transition_item_action_tal_expr_error')
        # missing tal_expression
        values = [{'meeting_transition': 'close',
                   'item_action': EXECUTE_EXPR_VALUE,
                   'tal_expression': ''}]
        self.assertEqual(cfg.validate_onMeetingTransitionItemActionToExecute(values),
                         tal_expr_error_msg)
        # tal_expression defined on a item_action WF transition
        values = [{'meeting_transition': 'close',
                   'item_action': 'accept',
                   'tal_expression': 'item/Title'}]
        self.assertEqual(cfg.validate_onMeetingTransitionItemActionToExecute(values),
                         tal_expr_error_msg)

        # valid
        values = [{'meeting_transition': 'close',
                   'item_action': EXECUTE_EXPR_VALUE,
                   'tal_expression': 'item/Title'},
                  {'meeting_transition': 'close',
                   'item_action': 'accept',
                   'tal_expression': ''}]
        self.assertFalse(cfg.validate_onMeetingTransitionItemActionToExecute(values))
        # bypass template_row_marker
        values.append({'meeting_transition': 'close',
                       'orderindex_': 'template_row_marker',
                       'item_action': EXECUTE_EXPR_VALUE,
                       'tal_expression': ''})
        self.assertFalse(cfg.validate_onMeetingTransitionItemActionToExecute(values))
        # 'template_row_marker' is ignored by datagridfield setter
        cfg.setOnMeetingTransitionItemActionToExecute(values)
        self.assertEqual(list(cfg.on_meeting_transition_item_action_to_execute),
                         [{'item_action': EXECUTE_EXPR_VALUE,
                           'meeting_transition': 'close',
                           'tal_expression': 'item/Title'},
                          {'item_action': 'accept',
                           'meeting_transition': 'close',
                           'tal_expression': ''}])

    def test_pm_AddingExistingSearchDoesNotBreak(self):
        '''
          Check that we can call MeetingConfig.createSearches and that if
          a search already exist, it does not break.
        '''
        cfg = self.meetingConfig
        # try to add a topic name 'searchmyitems' that already exist...
        self.assertTrue(hasattr(cfg.searches.searches_items, 'searchmyitems'))
        searchInfo = list(cfg._searchesInfo().items())[0]
        self.assertEqual(searchInfo[0], 'searchmyitems')
        self.meetingConfig.createSearches(OrderedDict((searchInfo, )))
        # we can evrn call it again with full searchesInfo
        cfg.createSearches(cfg._searchesInfo())

    def test_pm_MeetingManagersMayEditHarmlessConfigFields(self):
        '''A MeetingManager may edit some harmless fields on the MeetingConfig,
           make sure we specify the write_permission 'PloneMeeting: Write harmless config'
           on fields MeetingManagers may edit...'''
        self.changeUser('pmManager')
        cfg = self.meetingConfig
        # a MeetingManager is able to edit a MeetingConfig
        self.assertTrue(self.hasPermission(ModifyPortalContent, cfg))
        # every editable fields are protected by the 'PloneMeeting: Write harmless config' permission
        from plone.autoform.interfaces import WRITE_PERMISSIONS_KEY
        from plone.supermodel.utils import mergedTaggedValueDict
        from plonemeeting.core.content.meetingconfig import IMeetingConfig as IMeetingConfigDX
        write_perms = mergedTaggedValueDict(IMeetingConfigDX, WRITE_PERMISSIONS_KEY)
        editable_fields = []
        for field_name, permission in write_perms.items():
            if field_name in ('showinsearch', 'searchwords'):
                continue
            permission_title = get_permission_title(permission)
            if self.hasPermission(permission_title, cfg):
                editable_fields.append(field_name)
                self.assertEqual(
                    permission_title, WriteHarmlessConfig,
                    "Field '{0}' is editable by pmManager but has permission '{1}' instead of "
                    "WriteHarmlessConfig".format(field_name, permission))
        self.assertTrue('assembly' in editable_fields)

    def test_pm_EditFormShowsFieldsProtectedByConfigPermissions(self):
        '''The field write permissions are registered permission ids, so the
           edit form shows a field to a user who has its permission.
           A Manager has 'PloneMeeting: Write risky config', a MeetingManager
           only has 'PloneMeeting: Write harmless config'.'''
        cfg = self.meetingConfig

        def _edit_form_fields():
            form = cfg.restrictedTraverse('@@edit').form_instance
            form.update()
            # The edit form locks the config. The next user must open it too.
            ILockable(cfg).unlock()
            names = set(form.fields.keys())
            for group in form.groups:
                names.update(group.fields.keys())
            return names

        self.changeUser('siteadmin')
        self.assertTrue(self.hasPermission(WriteRiskyConfig, cfg))
        fields = _edit_form_fields()
        self.assertTrue('item_reference_format' in fields)
        self.assertTrue('short_name' in fields)
        self.assertTrue('assembly' in fields)
        self.changeUser('pmManager')
        self.assertFalse(self.hasPermission(WriteRiskyConfig, cfg))
        fields = _edit_form_fields()
        self.assertFalse('item_reference_format' in fields)
        self.assertFalse('short_name' in fields)
        self.assertTrue('assembly' in fields)

    def test_pm_LinkedGroupsCreatedCorrectly(self):
        '''When a meetingConfig is created, some groups are created and configured,
           make sure it is done correctly...'''
        cfg = self.meetingConfig
        cfgId = cfg.getId()
        existingGroupIds = self.portal.portal_groups.getGroupIds()
        # create mymeetings/cfgId folder for 'pmManager'
        self.changeUser('pmManager')
        self.tool.getPloneMeetingFolder(cfgId)
        pmManagerConfigFolder = getattr(self.portal.Members.pmManager.mymeetings, cfgId)
        # different groups are created for each MeetingConfig :
        # powerobservers
        # restrictedpowerobservers
        # budgetimpacteditors
        # meetingmanagers
        # itemtemplatesmanagers
        for suffix in MC_GROUP_SUFFIXES:
            groupId = '{0}_{1}'.format(cfgId, suffix)
            self.assertTrue(groupId in existingGroupIds)
            # for (restricted)powerobservers, it gets a Reader localrole on tool and MeetingConfig
            if suffix in ('powerobservers',
                          'restrictedpowerobservers',
                          ITEMTEMPLATESMANAGERS_GROUP_SUFFIX):
                # we have same reader usecase for every powerobservers
                if suffix == 'restrictedpowerobservers':
                    suffix = 'powerobservers'
                self.assertTrue(self.tool.__ac_local_roles__[groupId] == [READER_USECASES[suffix], ])
                self.assertTrue(cfg.__ac_local_roles__[groupId] == [READER_USECASES[suffix], ])
            # for meetingmanagers, it gets MeetingManager localrole on MeetingConfig
            # and every users meetingConfig folder
            if suffix == MEETINGMANAGERS_GROUP_SUFFIX:
                self.assertTrue(self.tool.__ac_local_roles__[groupId] == ['MeetingManager', ])
                self.assertTrue(cfg.__ac_local_roles__[groupId] == ['MeetingManager', ])
                # the _meetingmanagers group gets also MeetingManager localrole on every user meetingConfig folder
                self.assertTrue(pmManagerConfigFolder.__ac_local_roles__[groupId] == ['MeetingManager', ])
                # 'pmManager' is in each _meetingmanagers group
                self.assertTrue(groupId in self.member.getGroups())
            # for itemtemplatesmanagers, it gets a Manager localrole on itemtemplates MC subfolder
            if suffix == ITEMTEMPLATESMANAGERS_GROUP_SUFFIX:
                self.assertTrue(cfg.itemtemplates.__ac_local_roles__[groupId] == ['Manager'])

    def test_pm_ItemIconColor(self):
        '''When changing itemIconColor on the MeetingConfig, make sure the linked
           portal_type is also updated and the 'getIcon' metadata is updated as well.'''
        # create an item, it is using default itemIconColor, then change and check
        self.changeUser('pmCreator1')
        cfg = self.meetingConfig
        self.assertTrue(cfg.item_icon_color == "default")
        itemType = self.portal.portal_types[cfg.getItemTypeName()]
        self.assertTrue(itemType.icon_expr.endswith('MeetingItem.png'))
        # get one item of the config to check that these items are updated too
        itemInConfig = cfg.getRecurringItems()[0]
        item = self.create('MeetingItem')
        # the item's getIcon metadata is correct
        itemBrain = self.catalog(UID=item.UID())[0]
        itemInConfigBrain = self.catalog(UID=itemInConfig.UID(), isDefinedInTool=True)[0]
        self.assertEqual(itemBrain.getIcon, 'MeetingItem.png')
        self.assertEqual(itemInConfigBrain.getIcon, 'MeetingItem.png')
        otherColor = ITEM_ICON_COLORS[0]
        otherColorIconName = "MeetingItem{0}.png".format(ITEM_ICON_COLORS[0].capitalize())
        cfg.item_icon_color = otherColor
        notify(ObjectModifiedEvent(cfg))
        # portal_type was updated
        self.assertTrue(itemType.icon_expr.endswith(otherColorIconName))
        self.assertTrue(itemType.icon_expr_object)
        self.assertTrue(itemType.icon_expr.endswith(otherColorIconName))
        # 'getIcon' metadata was updated
        itemBrain = self.catalog(UID=item.UID())[0]
        itemInConfigBrain = self.catalog(UID=itemInConfig.UID(), isDefinedInTool=True)[0]
        self.assertEqual(itemBrain.getIcon, otherColorIconName)
        self.assertEqual(itemInConfigBrain.getIcon, otherColorIconName)

    def test_pm_CanNotRemoveUsedMeetingConfig(self):
        '''While removing a MeetingConfig, it should raise if it is used somewhere...'''
        # work with cfg2 where meetingConfigsToCloneTo and other_mc_correspondences are defined
        cfg = self.meetingConfig
        cfgId = cfg.getId()
        cfg2 = self.meetingConfig2
        cfg2Id = cfg2.getId()
        cfg2.setMeetingConfigsToCloneTo(
            ({'meeting_config': cfgId,
              'trigger_workflow_transitions_until': NO_TRIGGER_WF_TRANSITION_UNTIL},)
        )

        # a user can not delete the MeetingConfig
        self.changeUser('pmManager')
        self.assertRaises(Unauthorized, self.tool.manage_delObjects, [cfgId])
        # a site Manager can not delete it either, only the Zope admin can
        self.changeUser('siteadmin')
        self.assertRaises(Unauthorized, self.tool.manage_delObjects, [cfgId])
        self.assertFalse(IContentDeletable(cfg).mayDelete())
        self.changeUser('admin')
        self.assertTrue(IContentDeletable(cfg).mayDelete())

        # fails if a meeting exists
        self.changeUser('pmManager')
        meeting = self.create('Meeting')
        self.changeUser('admin')
        with self.assertRaises(BeforeDeleteException) as cm:
            self.tool.manage_delObjects([cfgId, ])
        can_not_delete_meetingconfig_meeting = \
            translate('can_not_delete_meetingconfig_meeting',
                      domain="plone",
                      context=self.request)
        self.assertEqual(str(cm.exception.args[0]), can_not_delete_meetingconfig_meeting)
        self.portal.restrictedTraverse('@@delete_givenuid')(meeting.UID())

        # fails if an item exists
        self.changeUser('pmManager')
        item = self.create('MeetingItem')
        self.changeUser('admin')
        with self.assertRaises(BeforeDeleteException) as cm:
            self.tool.manage_delObjects([cfgId, ])
        can_not_delete_meetingconfig_meetingitem = \
            translate('can_not_delete_meetingconfig_meetingitem',
                      domain="plone",
                      context=self.request)
        self.assertEqual(str(cm.exception.args[0]), can_not_delete_meetingconfig_meetingitem)
        self.portal.restrictedTraverse('@@delete_givenuid')(item.UID())

        # fails if another element than searches_xxx folder exists in the pmFolders
        self.changeUser('pmManager')
        pmFolder = self.tool.getPloneMeetingFolder(cfgId)
        afileId = pmFolder.invokeFactory('File', id='afile')
        afile = getattr(pmFolder, afileId)
        self.changeUser('admin')
        with self.assertRaises(BeforeDeleteException) as cm:
            self.tool.manage_delObjects([cfgId, ])
        can_not_delete_meetingconfig_meetingfolder = \
            translate('can_not_delete_meetingconfig_meetingfolder',
                      domain="plone",
                      context=self.request)
        self.assertEqual(str(cm.exception.args[0]), can_not_delete_meetingconfig_meetingfolder)
        self.portal.restrictedTraverse('@@delete_givenuid')(afile.UID())

        # fails if used in another MeetingConfig (meetingConfigsToCloneTo)
        with self.assertRaises(BeforeDeleteException) as cm:
            self.tool.manage_delObjects([cfgId, ])
        can_not_delete_meetingconfig_meetingconfig = \
            translate('can_not_delete_meetingconfig_meetingconfig',
                      mapping={'other_config_title': cfg2.Title()},
                      domain="plone",
                      context=self.request)
        self.assertEqual(str(cm.exception.args[0]), can_not_delete_meetingconfig_meetingconfig)
        cfg2.meeting_configs_to_clone_to = ()

        # fails if an annex_type is used by another MeetingConfig annex_type in other_mc_correspondences
        # here we use cfg2 where correspondences are defined
        self._removeConfigObjectsFor(cfg2)
        cfg.meeting_configs_to_clone_to = ()
        with self.assertRaises(BeforeDeleteException) as cm:
            self.tool.manage_delObjects([cfg2Id, ])
        can_not_delete_meetingconfig_annex_types = \
            translate('can_not_delete_meetingconfig_annex_types',
                      mapping={'other_config_title': safe_unicode(cfg.Title())},
                      domain="plone",
                      context=self.request)
        self.assertEqual(str(cm.exception.args[0]), can_not_delete_meetingconfig_annex_types)
        annex_types = _itemAnnexTypes(cfg)
        for annex_type in annex_types:
            annex_type.other_mc_correspondences = set()

        # items stored in MeetingConfig (recurring, itemtemplates) do not avoid removal
        self.assertTrue(cfg.recurringitems.objectIds())
        self.assertTrue(cfg.itemtemplates.objectIds())
        # everything ok, MeetingConfig may be deleted
        self.assertTrue(cfgId in self.tool.objectIds() and cfg2Id in self.tool.objectIds())
        self.tool.manage_delObjects([cfgId, cfg2Id])
        self.assertFalse(cfgId in self.tool.objectIds() or cfg2Id in self.tool.objectIds())
        # elements created by MeetingConfig were deleted (portal_types, groups, metingFolders)
        # portal_types
        all_portal_type_ids = self.portal.portal_types.listContentTypes()
        self.assertEqual([pt for pt in all_portal_type_ids if pt.endswith(cfg.short_name)], [])
        self.assertEqual([pt for pt in all_portal_type_ids if pt.endswith(cfg2.short_name)], [])
        # groups, cfg id is suffixed with different values
        all_group_ids = self.portal.portal_groups.listGroupIds()
        self.assertEqual([gr for gr in all_group_ids if gr.startswith('{0}_'.format(cfgId))], [])
        self.assertEqual([gr for gr in all_group_ids if gr.startswith('{0}_'.format(cfg2Id))], [])
        # meetingFolders
        for member_folder in self.portal.Members.objectValues():
            mymeetings = member_folder.get('mymeetings', None)
            if mymeetings:
                self.assertEqual(mymeetings.objectIds(), [])
            else:
                pm_logger.info(
                    "{0}: no 'mymeetings' folder for user '{1}'".format(
                        self._testMethodName, member_folder.id))

    def test_pm_ConfigLinkedGroupsRemovedWhenConfigDeleted(self, ):
        """When the MeetingConfig is deleted, created groups are removed too :
           - meetingmanagers group;
           - powerobservers groups;
           - budgetimpacteditors group;
           - itemtemplatesmanagers group.
           """
        self.changeUser('siteadmin')
        newCfg = self.create('MeetingConfig')
        newCfgId = newCfg.getId()
        # this created 5 groups
        created_groups = [groupId for groupId in self.portal.portal_groups.listGroupIds()
                          if groupId.startswith(newCfgId)]
        self.assertEqual(len(created_groups), 5)
        # remove the MeetingConfig, groups are removed as well
        # only the Zope admin may delete a MeetingConfig
        self.assertRaises(Unauthorized,
                          self.tool.restrictedTraverse('@@delete_givenuid'),
                          newCfg.UID())
        self.changeUser('admin')
        self.tool.restrictedTraverse('@@delete_givenuid')(newCfg.UID())
        self.assertFalse(newCfgId in self.tool.objectIds())
        created_groups = [groupId for groupId in self.portal.portal_groups.listGroupIds()
                          if groupId.startswith(newCfgId)]
        self.assertFalse(created_groups)

    def test_pm_SynchSearches(self):
        '''Test the synchSearches functionnality.'''
        cfg = self.meetingConfig
        # correctly synchronized when a new pmFolder is created
        createdFolders = [info[0] for info in cfg.subFoldersInfo[TOOL_FOLDER_SEARCHES][2]]
        self.changeUser('pmManager')
        pmFolder = self.getMeetingFolder()
        for createdFolder in createdFolders:
            self.assertTrue(createdFolder in pmFolder.objectIds())

    def test_pm_GetRecurringItems(self):
        """Test the MeetingConfig.getRecurringItems method."""
        self.changeUser('admin')
        cfg = self.meetingConfig
        # by default, returns active recurring items
        self.assertTrue([item.getId() for item in cfg.getRecurringItems()] ==
                        cfg.recurringitems.objectIds('MeetingItem'))
        # disbable first recurring item
        recItem1 = cfg.getRecurringItems()[0]
        self.do(recItem1, 'deactivate')
        self.assertTrue(recItem1.query_state() == 'inactive')
        activeRecItems = cfg.recurringitems.objectIds('MeetingItem')
        activeRecItems.remove(recItem1.getId())
        self.assertTrue([item.getId() for item in cfg.getRecurringItems()] == activeRecItems)
        # but we may nevertheless get also inactive items
        self.assertTrue([item.getId() for item in cfg.getRecurringItems(onlyActive=False)] ==
                        cfg.recurringitems.objectIds('MeetingItem'))

    def test_pm_NewDashboardCollectionColumns(self):
        """When a new collection is added, on save the right columns are selected
           from what is defined in the MeetingConfig.itemColumns or MeetingConfig.meetingColumns."""
        self.changeUser('siteadmin')
        cfg = self.meetingConfig
        searches = cfg.searches
        # item related collection
        newItemColId = searches.searches_items.invokeFactory('DashboardCollection', id='newItemCol')
        newItemCol = getattr(searches.searches_items, newItemColId)
        newItemCol.processForm(values={'dummy': None})
        itemColumns = list(cfg.item_columns)
        for column in DEFAULT_ITEM_COLUMNS:
            itemColumns.insert(column['position'], column['name'])
        self.assertEqual(newItemCol.customViewFields, tuple(itemColumns))
        # meeting related collection
        newMeetingColId = searches.searches_meetings.invokeFactory('DashboardCollection', id='newMeetingCol')
        newMeetingCol = getattr(searches.searches_meetings, newMeetingColId)
        newMeetingCol.processForm(values={'dummy': None})
        meetingColumns = list(cfg.meeting_columns)
        for column in DEFAULT_MEETING_COLUMNS:
            meetingColumns.insert(column['position'], column['name'])
        self.assertEqual(newMeetingCol.customViewFields, tuple(meetingColumns))
        # decision related collection
        newDecisionColId = searches.searches_decisions.invokeFactory('DashboardCollection', id='newDecisionCol')
        newDecisionCol = getattr(searches.searches_decisions, newDecisionColId)
        newDecisionCol.processForm(values={'dummy': None})
        self.assertEqual(newDecisionCol.customViewFields, tuple(meetingColumns))

    def test_pm_WorkflowsForGeneratedTypes(self):
        """Workflows used for the generated Meeting and MeetigItem portal_types
           are duplicated versions of what is selected in the MeetingConfig so it
           is possible to use the same workflow for several MeetingConfigs."""
        # Meeting and MeetingItem type is using a generated workflow
        cfg = self.meetingConfig
        itemWF = self.wfTool.getWorkflowsFor(cfg.getItemTypeName())[0]
        meetingWF = self.wfTool.getWorkflowsFor(cfg.getMeetingTypeName())[0]
        self.assertEqual(itemWF.id, '{0}__{1}'.format(cfg.getId(), cfg.getItemWorkflow()))
        self.assertEqual(itemWF.title, '{0}__{1}'.format(cfg.getId(), cfg.getItemWorkflow()))
        self.assertEqual(meetingWF.id, '{0}__{1}'.format(cfg.getId(), cfg.getMeetingWorkflow()))
        self.assertEqual(meetingWF.title, '{0}__{1}'.format(cfg.getId(), cfg.getMeetingWorkflow()))
        # MeetingItemTemplate and MeetingItemRecurring continue to use the activation_workflow
        itemRecurringWF = self.wfTool.getWorkflowsFor(cfg.getItemTypeName('MeetingItemRecurring'))[0]
        itemTemplateWF = self.wfTool.getWorkflowsFor(cfg.getItemTypeName('MeetingItemTemplate'))[0]
        self.assertEqual(itemRecurringWF.id, 'plonemeeting_activity_managers_workflow')
        self.assertEqual(itemTemplateWF.id, 'plonemeeting_activity_managers_workflow')

    def test_pm_UpdateAnnexConfidentiality(self):
        """Test the 'updateAnnexConfidentiality' method that will initialize every existing
           annexes to the default confidentiality defined on the annex type.  This is used
           when enabling confidentialty on an existing application."""
        self.changeUser('pmManager')
        item = self.create('MeetingItem')
        annex = self.addAnnex(item)
        # default value is used
        category = get_category_object(annex, annex.content_category)
        self.assertFalse(category.confidential)
        self.assertFalse(annex.confidential)

        # change default then update existing annexes
        category.confidential = True
        # raise Unauthorized if not Manager
        self.assertRaises(Unauthorized, self.meetingConfig.updateAnnexConfidentiality)
        self.changeUser('admin')
        self.meetingConfig.updateAnnexConfidentiality()
        # as the confidentiality was not enabled, nothing changed
        category_group = category.get_category_group()
        self.assertFalse(category_group.confidentiality_activated)
        self.assertFalse(annex.confidential)
        # now with confidentiality activated, default is set to True
        category_group.confidentiality_activated = True
        self.meetingConfig.updateAnnexConfidentiality()
        self.assertTrue(annex.confidential)

    def _usersToRemoveFromGroupsForUpdatePersonalLabels(self):
        """ """
        return []

    def test_pm_UpdatePersonalLabels(self):
        """Test the 'updatePersonalLabels' method that will activate a personal label
           on every existing items that were not modified for a given number of days."""
        cfg = self.meetingConfig
        # custom cleanup for profiles having extra roles
        self._removeUsersFromEveryGroups(self._usersToRemoveFromGroupsForUpdatePersonalLabels())
        # do not consider observers group as it changes too often from one WF to another...
        self._removePrincipalFromGroups('pmReviewer1', [self.developers_observers])
        self._removePrincipalFromGroups('pmObserver1', [self.developers_observers])
        self.changeUser('pmManager')
        item1 = self.create('MeetingItem')
        item2 = self.create('MeetingItem')
        # only for Managers
        self.assertRaises(Unauthorized, cfg.updatePersonalLabels)
        self.changeUser('siteadmin')
        # by default, it only updates items not modified for 30 days
        # so calling it will change nothing
        cfg.updatePersonalLabels(personal_labels=['personal-label'])
        item1_labeling = ILabeling(item1)
        item2_labeling = ILabeling(item2)
        self.assertEqual(item1_labeling.storage, {})
        self.assertEqual(item2_labeling.storage, {})
        cfg.updatePersonalLabels(personal_labels=['personal-label'], modified_since_days=0)
        self.assertEqual(
            sorted(item1_labeling.storage['personal-label']),
            ['budgetimpacteditor', 'pmCreator1', 'pmCreator1b', 'pmManager', 'powerobserver1'])
        self.assertEqual(
            sorted(item2_labeling.storage['personal-label']),
            ['budgetimpacteditor', 'pmCreator1', 'pmCreator1b', 'pmManager', 'powerobserver1'])
        # method takes into account users able to see the items
        # when item is proposed, powerobserver1 may not see it...
        self.proposeItem(item1)
        cfg.updatePersonalLabels(personal_labels=['personal-label'], modified_since_days=0)
        self.assertEqual(
            sorted(item1_labeling.storage['personal-label']),
            ['pmCreator1', 'pmCreator1b', 'pmManager', 'pmReviewer1', 'pmReviewerLevel2'])
        self.assertEqual(
            sorted(item2_labeling.storage['personal-label']),
            ['budgetimpacteditor', 'pmCreator1', 'pmCreator1b', 'pmManager', 'powerobserver1'])

        # test that only items older than given days are updated
        self.proposeItem(item2)
        item2.setModificationDate(DateTime() - 50)
        item2.reindexObject()
        cfg.updatePersonalLabels(personal_labels=['personal-label'], modified_since_days=30)
        # still olf value for item2
        self.assertEqual(
            sorted(item2_labeling.storage['personal-label']),
            ['budgetimpacteditor', 'pmCreator1', 'pmCreator1b', 'pmManager', 'powerobserver1'])

    def test_pm_ItemInConfigIsNotPastableToAnotherMC(self):
        """ """
        self.changeUser('siteadmin')
        cfg = self.meetingConfig
        cfg2 = self.meetingConfig2

        # item template
        item_template = cfg.itemtemplates.objectValues()[0]
        copied_data = cfg.itemtemplates.manage_copyObjects(ids=[item_template.getId()])
        # pastable locally
        self.assertEqual(len(cfg.itemtemplates.objectIds()), 3)
        cfg.itemtemplates.manage_pasteObjects(copied_data)
        self.assertEqual(len(cfg.itemtemplates.objectIds()), 4)
        # but not to another MC (Plone 6 raises ValueError, Plone 4 raised Unauthorized)
        self.assertRaises((Unauthorized, ValueError),
                          cfg2.itemtemplates.manage_pasteObjects, copied_data)

        # recurring item
        rec_item = cfg.recurringitems.objectValues()[0]
        copied_data = cfg.recurringitems.manage_copyObjects(ids=[rec_item.getId()])
        # pastable locally
        self.assertEqual(len(cfg.recurringitems.objectIds()), 2)
        cfg.recurringitems.manage_pasteObjects(copied_data)
        self.assertEqual(len(cfg.recurringitems.objectIds()), 3)
        # but not to another MC (Plone 6 raises ValueError, Plone 4 raised Unauthorized)
        self.assertRaises((Unauthorized, ValueError),
                          cfg2.recurringitems.manage_pasteObjects, copied_data)

    def test_pm_MaxShownListings(self):
        """Field MeetingConfig.maxShownListings is synchronized with faceted filter 'resultsperpage'."""
        # default value works while used in import_data, default is 100 here
        cfg = self.meetingConfig
        self.assertEqual(cfg.getMaxShownListings(), 100)
        # no resultsperpage widget on 'cfg.searches'
        self.assertIsNone(
            _get_criterion(
                cfg.searches,
                ResultsPerPageWidget.widget_type)
        )
        # filter on searches_items is synchronized
        criterion = _get_criterion(cfg.searches.searches_items, ResultsPerPageWidget.widget_type)
        # sync from cfg to faceted widget
        self.assertEqual(criterion.default, 100)
        cfg.setMaxShownListings(80)
        self.assertEqual(criterion.default, 80)
        self.assertEqual(cfg.getMaxShownListings(), 80)
        # sync from faceted widget to cfg
        criterion.default = 60
        self.assertEqual(criterion.default, 60)
        self.assertEqual(cfg.getMaxShownListings(), 60)

    def test_pm_UpdateLinkedPloneGroupsTitle(self):
        '''When the title of a MeetingConfig changed, the title of linked Plone groups is changed accordingly.'''
        cfg = self.meetingConfig
        cfgId = cfg.getId()
        cfgTitle = cfg.Title()
        for suffix in MC_GROUP_SUFFIXES:
            ploneGroup = self.portal.portal_groups.getGroupById('{0}_{1}'.format(cfgId, suffix))
            self.assertTrue(cfgTitle in ploneGroup.getProperty('title'))

        # update MeetingConfig title and check again
        cfgTitle = 'New cfg title'
        cfg.setTitle(cfgTitle)
        notify(ObjectModifiedEvent(cfg))
        # Plone groups title have been updated
        for suffix in MC_GROUP_SUFFIXES:
            ploneGroup = self.portal.portal_groups.getGroupById('{0}_{1}'.format(cfgId, suffix))
            self.assertTrue(cfgTitle in ploneGroup.getProperty('title'))

    def test_pm_LinkedPloneGroupsTitleWhenUsingConfigGroups(self):
        '''When cfg is in a configGroup, the title of created Plone groups is prepended with configGroup title.'''
        self.tool._set_config_groups(
            (
                {'label': 'ConfigGroup1', 'row_id': 'unique_id_1', 'full_label': 'Config Group 1'},
                {'label': 'ConfigGroup2', 'row_id': 'unique_id_2', 'full_label': 'Config Group 2'},
                {'label': 'ConfigGroup3', 'row_id': 'unique_id_3', 'full_label': 'Config Group 3'},
            )
        )
        cfg = self.meetingConfig
        cfgId = cfg.getId()
        self.assertEqual(cfg.getConfigGroup(), '')
        self.assertEqual(cfg.getConfigGroup(full=True), {})
        for suffix in MC_GROUP_SUFFIXES:
            ploneGroup = self.portal.portal_groups.getGroupById('{0}_{1}'.format(cfgId, suffix))
            self.assertFalse(ploneGroup.getProperty('title').startswith('ConfigGroup1'))

        # use a configGroup and check
        cfg.config_group = 'unique_id_1'
        notify(ObjectModifiedEvent(cfg))
        self.assertEqual(cfg.getConfigGroup(full=True),
                         {'label': 'ConfigGroup1', 'row_id': 'unique_id_1', 'full_label': 'Config Group 1'})
        # now linked Plone groups contain the configGroup title
        for suffix in MC_GROUP_SUFFIXES:
            ploneGroup = self.portal.portal_groups.getGroupById('{0}_{1}'.format(cfgId, suffix))
            self.assertTrue(ploneGroup.getProperty('title').startswith('ConfigGroup1'))

        # remove configGroup, and check
        cfg.config_group = ''
        notify(ObjectModifiedEvent(cfg))
        for suffix in MC_GROUP_SUFFIXES:
            ploneGroup = self.portal.portal_groups.getGroupById('{0}_{1}'.format(cfgId, suffix))
            self.assertFalse(ploneGroup.getProperty('title').startswith('ConfigGroup1'))

    def test_pm_ConfigFolderModifiedOnConfigFolderReorder(self):
        """When a subfolder of the MeetingConfig is reordered,
           the folder modification date is updated."""
        self.changeUser('siteadmin')
        cfg = self.meetingConfig
        categories_modified = cfg['categories'].modified()
        cfg['categories'].moveObjectsUp(['development'])
        self.assertNotEqual(categories_modified, cfg['categories'].modified())

    def test_pm_Update_cfgs(self):
        """ """
        self.changeUser('siteadmin')
        cfg = self.meetingConfig
        cfg.setWorkflowAdaptations(())
        notify(ObjectModifiedEvent(cfg))
        cfg2 = self.meetingConfig2
        cfg2.setWorkflowAdaptations(())
        notify(ObjectModifiedEvent(cfg2))
        cfg3 = self.create('MeetingConfig', workflowAdaptations=[])

        # test with normal value
        self.assertEqual(cfg2.places, '')
        self.assertEqual(cfg3.places, '')
        places = 'Place1\r\nPlace2\r\nPlace3\r\n'
        cfg.places = places
        cfg.update_cfgs(field_name='places')
        self.assertEqual(cfg2.places, places)
        self.assertEqual(cfg3.places, places)

        # test with dict and cfg_ids parameter
        cfg_value = [{'meeting_config': cfg2.getId(),
                      'trigger_workflow_transitions_until': NO_TRIGGER_WF_TRANSITION_UNTIL}]
        self.assertEqual(list(cfg.meeting_configs_to_clone_to), cfg_value)
        self.assertEqual(list(cfg2.meeting_configs_to_clone_to), [])
        self.assertEqual(list(cfg3.meeting_configs_to_clone_to), [])
        cfg.update_cfgs(field_name='meetingConfigsToCloneTo', cfg_ids=[cfg3.getId()])
        self.assertEqual(list(cfg.meeting_configs_to_clone_to), cfg_value)
        self.assertEqual(list(cfg2.meeting_configs_to_clone_to), [])
        self.assertEqual(list(cfg.meeting_configs_to_clone_to), cfg_value)
        # dict are copy
        cfg.meeting_configs_to_clone_to[0]['meeting_config'] = 'dummy'
        self.assertEqual(cfg.meeting_configs_to_clone_to[0]['meeting_config'], 'dummy')
        self.assertEqual(cfg3.meeting_configs_to_clone_to[0]['meeting_config'], cfg2.getId())
        cfg.meeting_configs_to_clone_to[0]['meeting_config'] = cfg2.getId()

        # if reload=True, at_post_edit_script is called
        # useful to reapply WFAdaptations for example
        # enable 'mark_not_applicable' WFAdaptation that adds the
        # 'marked_not_applicable' state to the item WF
        self.assertEqual(list(cfg.wf_adaptations), [])
        self.assertEqual(list(cfg2.wf_adaptations), [])
        self.assertEqual(list(cfg3.wf_adaptations), [])
        cfg_item_type_name = cfg.getItemTypeName()
        cfg2_item_type_name = cfg2.getItemTypeName()
        cfg3_item_type_name = cfg3.getItemTypeName()
        if 'return_to_proposing_group' in get_vocab_values(cfg, 'WorkflowAdaptations') and \
           'return_to_proposing_group' in get_vocab_values(cfg2, 'WorkflowAdaptations') and \
           'return_to_proposing_group' in get_vocab_values(cfg3, 'WorkflowAdaptations'):
            wfFor = self.wfTool.getWorkflowsFor
            self.assertFalse('returned_to_proposing_group' in wfFor(cfg_item_type_name)[0].states)
            self.assertFalse('returned_to_proposing_group' in wfFor(cfg2_item_type_name)[0].states)
            self.assertFalse('returned_to_proposing_group' in wfFor(cfg3_item_type_name)[0].states)
            cfg3.wf_adaptations = ['return_to_proposing_group']
            notify(ObjectModifiedEvent(cfg3))
            cfg3.update_cfgs(field_name='workflowAdaptations', reload=False)
            self.assertFalse('returned_to_proposing_group' in wfFor(cfg_item_type_name)[0].states)
            self.assertFalse('returned_to_proposing_group' in wfFor(cfg2_item_type_name)[0].states)
            self.assertTrue('returned_to_proposing_group' in wfFor(cfg3_item_type_name)[0].states)
            cfg3.update_cfgs(field_name='workflowAdaptations', reload=True)
            self.assertTrue('returned_to_proposing_group' in wfFor(cfg_item_type_name)[0].states)
            self.assertTrue('returned_to_proposing_group' in wfFor(cfg2_item_type_name)[0].states)
            self.assertTrue('returned_to_proposing_group' in wfFor(cfg3_item_type_name)[0].states)
        else:
            pm_logger.info("Could not test reload in test_pm_update_cfgs because wfAdaptation "
                           "'return_to_proposing_group' is not available")

    def test_pm_ConfigModifiedWhenFacetedChanged(self):
        """When faceted settings are changed (changed default collection in collectionwidget),
           MeetingConfig is modified (so cache is invalidated)."""
        cfg = self.meetingConfig
        self.changeUser('siteadmin')
        # change default collection, change from searchallitems to searchmyitems
        searches_items = cfg.searches.searches_items
        self.assertEqual(getCollectionLinkCriterion(searches_items).default, searches_items.searchallitems.UID())
        # _updateDefaultCollectionFor will trigger the event
        original_cfg_modified = cfg.modified()
        _updateDefaultCollectionFor(searches_items, searches_items.searchmyitems.UID())
        self.assertNotEqual(original_cfg_modified, cfg.modified())

    def test_pm_ItemInConfigProvidesIConfigElementNotOtherItems(self):
        """Item created in MeetingConfig (recurring, itemtemplate) will provide IConfigElement,
           but not items created in the application."""
        cfg = self.meetingConfig
        self.changeUser('siteadmin')
        # recurring item
        recurring_item = cfg.recurringitems.objectValues()[0]
        self.assertTrue(IConfigElement.providedBy(recurring_item))
        # item template
        item_template = cfg.itemtemplates.objectValues()[0]
        self.assertTrue(IConfigElement.providedBy(item_template))

        # fresh item
        self.changeUser('pmManager')
        item = self.create('MeetingItem')
        self.assertFalse(IConfigElement.providedBy(item))
        # item from item template
        pmFolder = self.getMeetingFolder()
        view = pmFolder.restrictedTraverse('@@createitemfromtemplate')
        itemFromTemplate = view.createItemFromTemplate(item_template.UID())
        self.assertFalse(IConfigElement.providedBy(itemFromTemplate))
        # recurring item
        meeting = self.create('Meeting')
        recurring_item = meeting.get_items()[0]
        self.assertFalse(IConfigElement.providedBy(recurring_item))

    def test_pm_ConfigModifiedWhenConfigElementAddedModifiedRemoved(self):
        """When any element contained in a MeetingConfig is added/modified/removed,
           MeetingConfig.modified is updated so caching is invalidated."""
        cfg = self.meetingConfig
        # only the Zope admin can manage PODTemplates of any kind
        self.changeUser('admin')
        original_cfg_modified = cfg.modified()

        # edit a POD template
        pod_template = [pt for pt in cfg.podtemplates.objectValues()
                        if pt.portal_type == 'ConfigurablePODTemplate'][0]
        notify(ObjectModifiedEvent(pod_template))
        pod_template_cfg_modified = cfg.modified()
        self.assertNotEqual(original_cfg_modified, pod_template_cfg_modified)

        # edit a POD style template
        style_template = [st for st in cfg.podtemplates.objectValues()
                          if st.portal_type == 'StyleTemplate'][0]
        notify(ObjectModifiedEvent(style_template))
        style_template_cfg_modified = cfg.modified()
        self.assertNotEqual(pod_template_cfg_modified, style_template_cfg_modified)

        # edit a Dashboard POD template
        dashboard_template = [dt for dt in cfg.podtemplates.objectValues()
                              if dt.portal_type == 'DashboardPODTemplate'][0]
        notify(ObjectModifiedEvent(dashboard_template))
        dashboard_template_cfg_modified = cfg.modified()
        self.assertNotEqual(style_template_cfg_modified, dashboard_template_cfg_modified)

        # edit a ContentCategory
        self.changeUser('siteadmin')
        content_category = cfg.annexes_types.item_annexes.objectValues()[0]
        notify(ObjectModifiedEvent(content_category))
        content_category_cfg_modified = cfg.modified()
        self.assertNotEqual(dashboard_template_cfg_modified, content_category_cfg_modified)

        # edit a meetingcategory
        category = cfg.categories.objectValues()[0]
        notify(ObjectModifiedEvent(category))
        category_cfg_modified = cfg.modified()
        self.assertNotEqual(content_category_cfg_modified, category_cfg_modified)

        # edit a Collection
        collection = cfg.searches.searches_items.objectValues()[0]
        notify(ObjectModifiedEvent(collection))
        collection_cfg_modified = cfg.modified()
        self.assertNotEqual(category_cfg_modified, collection_cfg_modified)

        # recurring item
        recurring_item = cfg.recurringitems.objectValues()[0]
        notify(ObjectModifiedEvent(recurring_item))
        recurring_item_cfg_modified = cfg.modified()
        self.assertNotEqual(collection_cfg_modified, recurring_item_cfg_modified)

        # item template
        item_template = cfg.itemtemplates.objectValues()[0]
        notify(ObjectModifiedEvent(item_template))
        item_template_cfg_modified = cfg.modified()
        self.assertNotEqual(recurring_item_cfg_modified, item_template_cfg_modified)

        # test add and remove a POD template using pod_template_to_use
        # add
        # only the Zope admin can manage PODTemplates of any kind
        self.changeUser('admin')
        new_pod_template = self.create(
            'ConfigurablePODTemplate',
            pod_template_to_use=cfg.podtemplates.itemTemplate.UID())
        new_pod_template_cfg_modified = cfg.modified()
        self.assertNotEqual(item_template_cfg_modified, new_pod_template_cfg_modified)
        # remove
        self.deleteAsManager(new_pod_template.UID())
        new_pod_template_removed_cfg_modified = cfg.modified()
        self.assertNotEqual(new_pod_template_cfg_modified, new_pod_template_removed_cfg_modified)

    def test_pm_PODTemplateOnlyCreatedModifiedDeletedByZopeAdmin(self):
        """Only a Zope admin can create, modify or delete a PODTemplate of any kind."""
        cfg = self.meetingConfig
        portal_types = ['ConfigurablePODTemplate', 'StyleTemplate', 'DashboardPODTemplate', 'PODTemplate', 'MailingLoopTemplate', 'SubTemplate']
        containers = [self.portal, cfg.podtemplates]
        # trying to add these portal_types anywhere we lead to Unauthorized
        self.changeUser('siteadmin')
        for portal_type in portal_types:
            # check in portal and in MeetingConfig
            # on portal more types could be addable
            for container in containers:
                # create
                allowed_type_ids = [allowed_type.getId() for allowed_type in container.allowedContentTypes()]
                if portal_type in allowed_type_ids:
                    self.assertRaises(
                        Unauthorized, api.content.create, type=portal_type, title='template', container=container)
                # modify
                templates = [template for template in container.objectValues()
                             if template.portal_type == portal_type]
                if templates:
                    self.assertRaises(Unauthorized, notify, (ObjectModifiedEvent(templates[0])))
                else:
                    pm_logger.info(
                        "Could not find an element with portal_type {0} in "
                        "container at {1}".format(portal_type, container.absolute_url_path()))
                    continue
                # delete
                self.assertFalse(IContentDeletable(templates[0]).mayDelete())
                self.assertRaises(Unauthorized, container.manage_delObjects, [templates[0].getId()])
        # OK as zope admin
        self.changeUser('admin')
        for portal_type in portal_types:
            for container in containers:
                # create
                allowed_type_ids = [allowed_type.getId() for allowed_type in container.allowedContentTypes()]
                if portal_type in allowed_type_ids:
                    api.content.create(
                        type=portal_type,
                        title='template',
                        container=container,
                        odt_file=self._annex_file_content(annexFile=self.annexFileODT))
                # modify
                templates = [template for template in container.objectValues()
                             if template.portal_type == portal_type]
                if templates:
                    notify(ObjectModifiedEvent(templates[0]))
                else:
                    pm_logger.info(
                        "Could not find an element with portal_type {0} in "
                        "container at {1}".format(portal_type, container.absolute_url_path()))
                    continue
                # delete
                self.assertTrue(IContentDeletable(templates[0]).mayDelete())
                container.manage_delObjects([templates[0].getId()])

    def test_pm_ConfigActionsPanelBackLink(self):
        """The actions panel of an element of the configuration renders
           a "Back" button when it does not use icons."""
        cfg = self.meetingConfig
        self.changeUser('siteadmin')
        pod_template = cfg.podtemplates.objectValues()[0]
        category = cfg.categories.objectValues()[0]
        for obj, back_url in (
                (pod_template, '{0}?pageName=doc#podtemplates'.format(cfg.absolute_url())),
                (category, '{0}?pageName=data#categories'.format(cfg.absolute_url())),
                (self.developers, self.portal.contacts.get('orgs-searches').absolute_url())):
            rendered = obj.restrictedTraverse('@@actions_panel')(useIcons=False)
            self.assertTrue('apButtonAction_backLink' in rendered)
            self.assertTrue("window.open('{0}', '_parent')".format(back_url) in rendered)
            rendered = obj.restrictedTraverse('@@actions_panel')(useIcons=True)
            self.assertFalse('apButtonAction_backLink' in rendered)
        # the panel shows the "Back" button when it is the only action
        self.changeUser('pmManager')
        rendered = pod_template.restrictedTraverse('@@actions_panel')(useIcons=False)
        self.assertTrue('apButtonAction_backLink' in rendered)
        self.assertFalse('apButtonAction_edit' in rendered)

    def test_pm_UsedLabelCanNotBeRemoved(self):
        """A ftw.labels label that is used on an item or in the MeetingConfig can not be removed."""
        self._enableField('labels')
        cfg = self.meetingConfig
        self.changeUser('pmManager')
        item = self.create('MeetingItem')
        label_id = 'personal-label'
        # add a label
        labelingview = item.restrictedTraverse('@@labeling')
        self.request.form['label_id'] = label_id
        self.request.form['active'] = 'False'
        labelingview.pers_update()
        item_labeling = ILabeling(item)
        self.assertEqual(item_labeling.storage, {label_id: ['pmManager']})
        jar = ILabelJar(cfg)
        self.assertTrue(label_id in jar.storage)
        # trying to remove a used label will redirect and show a message
        # but the label is not removed
        jar.remove(label_id=label_id)
        self.assertTrue(label_id in jar.storage)
        self.request.form['active'] = 'True'
        labelingview.pers_update()
        self.assertEqual(item_labeling.storage, {})
        self.assertTrue(jar.remove(label_id=label_id))
        self.assertFalse(label_id in jar.storage)
        # same if used in MeetingConfig.labels_config
        label_id = 'label'
        config = list(cfg.labels_config)
        new_config = deepcopy(config[0])
        new_config['label_id'] = label_id
        config.append(new_config)
        cfg.labels_config = config
        self.assertTrue(label_id in jar.storage)
        # try to remove, still there
        jar.remove(label_id=label_id)
        self.assertTrue(label_id in jar.storage)
        # remove from labels_config, will be removable from jar
        cfg.labels_config = [config[0]]
        jar.remove(label_id=label_id)
        self.assertFalse(label_id in jar.storage)

    def test_pm_ConfigModifiedWhenFTWLabelManaged(self):
        """MeetingConfig is modified when a label is added/updated/removed.
           As the 'plonemeeting.core.vocabularies.ftwlabelsforfacetedfiltervocabulary'
           relies on MeetingConfig modified, it's cache is invalidated as well."""
        cfg = self.meetingConfig
        self.changeUser('siteadmin')
        jar = ILabelJar(cfg)
        # vocabulary
        pmFolder = self.getMeetingFolder()
        vocab_factory = get_vocab(
            pmFolder,
            'plonemeeting.core.vocabularies.ftwlabelsforfacetedfiltervocabulary',
            only_factory=True)
        # add a label
        label_id = 'new-added-label'
        self.assertFalse(label_id in vocab_factory(pmFolder))
        config_modified_before_add = cfg.modified()
        jar.add(title='New added label', color='red', by_user=False)
        self.assertTrue(cfg.modified() > config_modified_before_add)
        self.assertTrue(label_id in vocab_factory(pmFolder))
        self.assertEqual(vocab_factory(pmFolder).getTerm(label_id).title, 'New added label')

        # update a label
        config_modified_before_update = cfg.modified()
        jar.update(label_id='new-added-label',
                   title='New added label2',
                   color='red',
                   by_user=False)
        self.assertTrue(cfg.modified() > config_modified_before_update)
        self.assertEqual(vocab_factory(pmFolder).getTerm(label_id).title, 'New added label2')

        # remove a label
        config_modified_before_remove = cfg.modified()
        jar.remove('new-added-label')
        self.assertTrue(cfg.modified() > config_modified_before_remove)
        self.assertFalse(label_id in vocab_factory(pmFolder))

    def test_pm_Validate_labelsConfig(self):
        '''Test the MeetingConfig.labelsConfigpowerObservers validation.'''
        cfg = self.meetingConfig
        self.assertFalse(cfg.validate_labelsConfig(cfg.getLabelsConfig()))
        # first line must be about '*'
        config = list(cfg.getLabelsConfig())
        new_config = deepcopy(config[0])
        new_config['label_id'] = "label"
        config.insert(0, new_config)
        cfg.labels_config = config
        # first config must be about "*"
        error_msg = translate(
            u'labels_config_first_row_must_be_default_config',
            domain='PloneMeeting',
            context=self.request)
        self.assertEqual(cfg.validate_labelsConfig(cfg.getLabelsConfig()), error_msg)
        # can not have several rows about same label
        error_msg = translate(
            u'labels_config_can_not_have_several_config_for_same_label',
            domain='PloneMeeting',
            context=self.request)
        config = list(cfg.getLabelsConfig())
        config[0]['label_id'] = "*"
        cfg.labels_config = config
        self.assertEqual(cfg.validate_labelsConfig(cfg.getLabelsConfig()), error_msg)
        # workable config
        config = list(cfg.getLabelsConfig())
        config[1]['label_id'] = "label"
        cfg.labels_config = config
        self.assertFalse(cfg.validate_labelsConfig(cfg.getLabelsConfig()))

    def test_pm_Validate_powerObservers(self):
        '''Test the MeetingConfig.powerObservers validation.
           We check that :
           - we do not have same value for 'label';
           - if we remove a line :
             - the power observer is not used in any other MeetingConfig fields;
             - not used in a 'hide_decisions_when_under_writing'__po__' wfa;
             - the linked Plone groups is empty.'''
        cfg = self.meetingConfig
        values = [
            {'item_access_on': '',
             'item_states': ['accepted'],
             'label': 'Power observers \xe9',
             'meeting_access_on': '',
             'meeting_states': ['closed'],
             'orderindex_': '1',
             'row_id': 'powerobservers'},
            {'item_access_on': '',
             'item_states': ['accepted'],
             'label': 'Restricted power observers \xe9',
             'meeting_access_on': '',
             'meeting_states': ['closed'],
             'orderindex_': '2',
             'row_id': 'restrictedpowerobservers'},
            {'item_access_on': '',
             'item_states': [],
             'label': '',
             'meeting_access_on': '',
             'meeting_states': [],
             'orderindex_': 'template_row_marker',
             'row_id': ''}]

        self.assertFalse(cfg.validate_powerObservers(values))

        # twice same label
        values = [
            {'item_access_on': '',
             'item_states': ['accepted'],
             'label': 'Label',
             'meeting_access_on': '',
             'meeting_states': ['closed'],
             'orderindex_': '1',
             'row_id': 'powerobservers'},
            {'item_access_on': '',
             'item_states': ['accepted'],
             'label': 'Label',
             'meeting_access_on': '',
             'meeting_states': ['closed'],
             'orderindex_': '2',
             'row_id': 'restrictedpowerobservers'}]

        same_label_error_msg = translate(
            'power_observer_same_label_error',
            domain='PloneMeeting',
            context=self.portal.REQUEST)
        self.assertEqual(cfg.validate_powerObservers(values), same_label_error_msg)

        # remove a used powerObserver (restrictedpowerobservers)
        # used in MeetingConfig fields
        self.assertTrue('restrictedpowerobservers' in cfg.restrict_access_to_secret_items_to)
        values = [
            {'item_access_on': '',
             'item_states': ['accepted'],
             'label': 'Power observers \xe9',
             'meeting_access_on': '',
             'meeting_states': ['closed'],
             'row_id': 'powerobservers'}]
        used_in_fields_error_msg = translate(
            'power_observer_removed_used_in_fields',
            domain='PloneMeeting',
            context=self.portal.REQUEST)
        plone_group_not_empty_error_msg = translate(
            'power_observer_removed_plone_group_not_empty',
            domain='PloneMeeting',
            context=self.portal.REQUEST)
        self.assertEqual(cfg.validate_powerObservers(values), used_in_fields_error_msg)
        cfg.restrict_access_to_secret_items_to = ()
        # also check configgroup_ prefixed fields
        cfg.item_annex_confidential_visible_for = ('configgroup_restrictedpowerobservers',)
        self.assertEqual(cfg.validate_powerObservers(values), used_in_fields_error_msg)
        cfg.item_annex_confidential_visible_for = ()
        self.assertEqual(cfg.validate_powerObservers(values), plone_group_not_empty_error_msg)

        # used as WFA
        if self._check_wfa_available(['hide_decisions_when_under_writing__po__restrictedpowerobservers']):
            self._activate_wfas(('hide_decisions_when_under_writing__po__restrictedpowerobservers', ))
            self.assertEqual(cfg.validate_powerObservers(values), used_in_fields_error_msg)
            self._activate_wfas(())
            self.assertEqual(cfg.validate_powerObservers(values), plone_group_not_empty_error_msg)

        # linked Plone group is not empty
        plone_group_id = '{0}_{1}'.format(cfg.getId(), 'restrictedpowerobservers')
        plone_group = api.group.get(plone_group_id)
        self.assertEqual(plone_group.getMemberIds(), ['restrictedpowerobserver1'])
        self.assertEqual(cfg.validate_powerObservers(values), plone_group_not_empty_error_msg)
        self._removePrincipalFromGroups('restrictedpowerobserver1', [plone_group_id])
        # validates with removed power observer
        self.assertFalse(cfg.validate_powerObservers(values))
        cfg.setPowerObservers(values)
        # the linked Plone group was removed
        self.assertFalse(api.group.get(plone_group_id))

    def test_pm_Validate_itemWFValidationLevels_removed_used_state_item(self):
        """Test MeetingConfig.validate_itemWFValidationLevels, if we remove a validation
           level state that is used by an item."""
        cfg = self.meetingConfig
        # make sure we use default itemWFValidationLevels,
        # useful when test executed with custom profile
        self._setUpDefaultItemWFValidationLevels(cfg)
        # make sure not used in config
        cfg.item_advice_states = ()
        cfg.item_advice_edit_states = ()

        # itemcreated level is mandatory
        level_itemcreated_error = \
            translate('item_wf_val_states_itemcreated_mandatory',
                      domain='PloneMeeting',
                      context=self.request)
        # values_disabled_itemcreated
        self._disableItemValidationLevel(cfg, level='itemcreated')
        values_disabled_itemcreated = deepcopy(cfg.getItemWFValidationLevels())
        self._enableItemValidationLevel(cfg, level='itemcreated')
        self.assertEqual(cfg.validate_itemWFValidationLevels(values_disabled_itemcreated),
                         level_itemcreated_error)

        # remove a state that is not in use
        self.assertEqual(cfg.getItemWFValidationLevels(data='state', only_enabled=True),
                         ['itemcreated', 'proposed'])
        # values_disabled_proposed
        self._disableItemValidationLevel(cfg, level='proposed')
        values_disabled_proposed = deepcopy(cfg.getItemWFValidationLevels())
        self._enableItemValidationLevel(cfg, level='proposed')
        self.assertFalse(cfg.validate_itemWFValidationLevels(values_disabled_proposed))

        # create an item that will be itemcreated
        self.changeUser('pmManager')
        item = self.create('MeetingItem')
        self.assertEqual(item.query_state(), 'itemcreated')
        self.do(item, 'propose')
        self.assertEqual(item.query_state(), 'proposed')
        level_removed_error = \
            translate('item_wf_val_states_can_not_be_removed_in_use',
                      domain='PloneMeeting',
                      mapping={'item_state': "Proposed",
                               'item_url': item.absolute_url()},
                      context=self.request)
        self.assertEqual(cfg.validate_itemWFValidationLevels(values_disabled_proposed),
                         level_removed_error)

        # delete item then validation is correct
        self.deleteAsManager(item.UID())
        self.assertFalse(cfg.validate_itemWFValidationLevels(values_disabled_proposed))

    def test_pm_Validate_itemWFValidationLevels_removed_depending_used_state_item(self):
        """Test MeetingConfig.validate_itemWFValidationLevels, if we remove a validation
           level state that is used by an item, not directly but by a workflowAdaptation
           that is using it, like for example the "prevalidated_waiting_advices" states."""
        # ease override by subproducts
        cfg = self.meetingConfig
        if not self._check_wfa_available(['waiting_advices']):
            return

        proposed_state = self._stateMappingFor('proposed')
        # config, fix original_WAITING_ADVICES_FROM_STATES when called from subplugin
        from plonemeeting.core.model import adaptations
        original_WAITING_ADVICES_FROM_STATES = deepcopy(adaptations.WAITING_ADVICES_FROM_STATES)
        adaptations.WAITING_ADVICES_FROM_STATES = {'*': (
            {'from_states': (proposed_state, ),
             'back_states': (proposed_state, ),
             'perm_cloned_states': (proposed_state, ),
             'remove_modify_access': True,
             'use_custom_icon': False,
             'use_custom_back_transition_title_for': (),
             'use_custom_state_title': True, },), }

        waiting_advices_proposed_state = '{0}_waiting_advices'.format(
            proposed_state)
        cfg.item_advice_states = (waiting_advices_proposed_state,)
        cfg.item_advice_edit_states = (waiting_advices_proposed_state,)
        cfg.item_advice_view_states = (waiting_advices_proposed_state,)

        # add item and set it in waiting_advices_proposed_state
        self.changeUser('pmManager')
        self._activate_wfas(('waiting_advices', ))
        item = self.create('MeetingItem')
        item.optional_advisers = (self.vendors_uid, )
        self.proposeItem(item)
        self._setItemToWaitingAdvices(item, 'wait_advices_from_{}'.format(proposed_state))
        # values_disabled_proposed
        self._disableItemValidationLevel(cfg, level=proposed_state)
        values_disabled_proposed = deepcopy(cfg.getItemWFValidationLevels())
        self._enableItemValidationLevel(cfg, level=proposed_state)
        proposed_state = cfg.getItemWorkflow(True).states['%s_waiting_advices' % proposed_state]
        translated_proposed_state = translate(
            safe_unicode(proposed_state.title), domain="plone", context=self.request)
        level_removed_error = \
            translate(
                'item_wf_val_states_can_not_be_removed_in_use',
                domain='PloneMeeting',
                mapping={'item_state': translated_proposed_state,
                         'item_url': item.absolute_url()},
                context=self.request)
        self.assertEqual(cfg.validate_itemWFValidationLevels(values_disabled_proposed),
                         level_removed_error)
        # back to original configuration
        adaptations.WAITING_ADVICES_FROM_STATES = original_WAITING_ADVICES_FROM_STATES

    def test_pm_Validate_itemWFValidationLevels_removed_used_state_in_config(self):
        """Test MeetingConfig.validate_itemWFValidationLevels, if we remove a validation
           level state that is used by the MeetingConfig."""
        cfg = self.meetingConfig
        cfg.item_advice_edit_states = ()
        # itemcreated level is mandatory
        proposed_state = cfg.getItemWorkflow(True).states[self._stateMappingFor('proposed')]
        proposed_state_id = proposed_state.getId()
        translated_proposed_state = translate(safe_unicode(proposed_state.title), domain="plone")
        level_removed_config_error = \
            translate('state_or_transition_can_not_be_removed_in_use_config',
                      mapping={'state_or_transition': translated_proposed_state,
                               'cfg_field_name': 'Item states allowing to define advices', },
                      domain='PloneMeeting',
                      context=self.request)
        # values_disabled_proposed
        self._disableItemValidationLevel(cfg, level=proposed_state_id)
        values_disabled_proposed = deepcopy(cfg.getItemWFValidationLevels())
        self._enableItemValidationLevel(cfg, level=proposed_state_id)
        # used in itemAdviceStates, as state
        self.assertEqual(cfg.validate_itemWFValidationLevels(values_disabled_proposed),
                         level_removed_config_error)
        cfg.item_advice_states = ()
        # also for field itemObserversStates
        level_removed_config_error = \
            translate(
                'state_or_transition_can_not_be_removed_in_use_config',
                mapping={'state_or_transition': translated_proposed_state,
                         'cfg_field_name':
                         'Restrict observers access to item to following states', },
                domain='PloneMeeting',
                context=self.request)
        cfg.item_observers_states = (self._stateMappingFor('proposed', ))
        self.assertEqual(cfg.validate_itemWFValidationLevels(values_disabled_proposed),
                         level_removed_config_error)
        cfg.item_observers_states = ()
        # used in transitionsToConfirm, as transition
        cfg.transitions_to_confirm = ('MeetingItem.%s' % proposed_state_id, 'MeetingItem.validate')
        level_removed_config_error = \
            translate('state_or_transition_can_not_be_removed_in_use_config',
                      mapping={'state_or_transition': translated_proposed_state,
                               'cfg_field_name': 'Transitions to confirm', },
                      domain='PloneMeeting',
                      context=self.request)
        self.assertEqual(cfg.validate_itemWFValidationLevels(values_disabled_proposed),
                         level_removed_config_error)
        # make no more used
        cfg.item_advice_edit_states = ()
        cfg.transitions_to_confirm = ()
        self.assertFalse(cfg.validate_itemWFValidationLevels(values_disabled_proposed))
        # could be used in another cfg field meetingConfigsToCloneTo.trigger_workflow_transitions_until
        cfg2 = self.meetingConfig2
        cfg_id = cfg.getId()
        tr = get_leading_transitions(
            cfg.getItemWorkflow(True), self._stateMappingFor('proposed'),
            not_starting_with="back")[0]
        error_msg = translate(
            'state_or_transition_can_not_be_removed_in_use_other_config',
            domain='PloneMeeting',
            mapping={
                'transition': translate(
                    tr.title,
                    domain="plone",
                    context=self.request),
                'parameter_label': translate(
                    "PloneMeeting_label_meetingConfigsToCloneTo",
                    domain="PloneMeeting",
                    context=self.request),
                'other_cfg_title': safe_unicode(cfg2.Title()), },
            context=self.request)
        cfg2.setMeetingConfigsToCloneTo(
            ({'meeting_config': '%s' % cfg_id,
              'trigger_workflow_transitions_until': '%s.%s' % (cfg_id, tr.id)},))
        self.assertEqual(
            cfg.validate_itemWFValidationLevels(values_disabled_proposed), error_msg)
        # ok if transition not used
        cfg2.setMeetingConfigsToCloneTo(
            ({'meeting_config': '%s' % cfg_id,
              'trigger_workflow_transitions_until': NO_TRIGGER_WF_TRANSITION_UNTIL},))
        self.assertFalse(cfg.validate_itemWFValidationLevels(values_disabled_proposed))

    def test_pm_Validate_itemWFValidationLevels_data_format(self):
        """Test MeetingConfig.validate_itemWFValidationLevels data format:
           - the "itemcreated" line must always be the first line,
             can not be removed, may only be disabled;
           - identifier columns (state, leading_transition, back_transition)
             must respect alpha format (letters without accent/blank/number);
           - the values in the "back_transition" column must always start with "back".
        """
        cfg = self.meetingConfig
        # make sure not used in config
        cfg.item_advice_states = ()
        cfg.item_advice_edit_states = ()

        # the "itemcreated" row must exist as first row
        # itemcreated level is mandatory
        level_itemcreated_error = \
            translate('item_wf_val_states_itemcreated_must_exist',
                      domain='PloneMeeting',
                      context=self.request)
        self.assertEqual(cfg.validate_itemWFValidationLevels([]),
                         level_itemcreated_error)

        # every values in the "back_transition" column must start with "back"
        back_transition_error = \
            translate('item_wf_val_states_back_transition_must_start_with_back',
                      domain='PloneMeeting',
                      context=self.request)
        orig_item_wf_val_levels = cfg.getItemWFValidationLevels()
        back_tr_item_wf_val_levels = deepcopy(orig_item_wf_val_levels)
        back_tr_item_wf_val_levels[1]['back_transition'] = "dummyTransitionId"
        self.assertEqual(cfg.validate_itemWFValidationLevels(back_tr_item_wf_val_levels),
                         back_transition_error)

        # every identifier columns must respect alpha/num format
        wrong_format_error = \
            translate('item_wf_val_states_wrong_identifier_format',
                      domain='PloneMeeting',
                      context=self.request)
        format_item_wf_val_levels = deepcopy(orig_item_wf_val_levels)
        # state
        format_item_wf_val_levels[1]['state'] = "prop osed"
        self.assertEqual(cfg.validate_itemWFValidationLevels(format_item_wf_val_levels),
                         wrong_format_error)
        # leading_transition
        format_item_wf_val_levels[1]['state'] = "proposed"
        format_item_wf_val_levels[1]['leading_transition'] = "proposé"
        self.assertEqual(cfg.validate_itemWFValidationLevels(format_item_wf_val_levels),
                         wrong_format_error)
        # back_transition
        format_item_wf_val_levels[1]['leading_transition'] = "propose"
        format_item_wf_val_levels[1]['back_transition'] = "backToProposé"
        self.assertEqual(cfg.validate_itemWFValidationLevels(format_item_wf_val_levels),
                         wrong_format_error)
        format_item_wf_val_levels[1]['back_transition'] = "backToProposed"
        self.assertFalse(cfg.validate_itemWFValidationLevels(format_item_wf_val_levels))

    def test_pm_RemoveAnnexesPreviewsOnMeetingClosure(self):
        """When MeetingConfig.removeAnnexesPreviewsOnMeetingClosure is True,
           previews of annexes are deleted when the meeting is closed."""
        self._enableAutoConvert()
        cfg = self.meetingConfig
        self.changeUser('pmManager')
        meeting = self.create('Meeting')
        item = self.create('MeetingItem')
        annex = self.addAnnex(item)
        annex_decision = self.addAnnex(item, relatedTo='item_decision')
        # preview for this will not be removed
        preview_annex = self.addAnnex(
            item, annexType='preview-annex', annexFile=self.annexFilePDF)
        infos = _categorized_elements(item)
        self.assertEqual(infos[annex.UID()]['preview_status'], 'converted')
        self.assertEqual(infos[annex_decision.UID()]['preview_status'], 'converted')
        self.assertEqual(infos[preview_annex.UID()]['preview_status'], 'converted')
        # removeAnnexesPreviewsOnMeetingClosure=False
        self.assertFalse(cfg.remove_annexes_previews_on_meeting_closure)
        self.presentItem(item)
        self.closeMeeting(meeting)
        self.assertEqual(meeting.query_state(), 'closed')
        self.assertEqual(infos[annex.UID()]['preview_status'], 'converted')
        self.assertEqual(infos[annex_decision.UID()]['preview_status'], 'converted')
        self.assertEqual(infos[preview_annex.UID()]['preview_status'], 'converted')
        # removeAnnexesPreviewsOnMeetingClosure=True
        cfg.remove_annexes_previews_on_meeting_closure = True
        self.backToState(meeting, 'created')
        self.closeMeeting(meeting)
        self.assertEqual(meeting.query_state(), 'closed')
        infos = _categorized_elements(item)
        self.assertEqual(infos[annex.UID()]['preview_status'], 'not_converted')
        self.assertEqual(infos[annex_decision.UID()]['preview_status'], 'not_converted')
        self.assertEqual(infos[preview_annex.UID()]['preview_status'], 'converted')
        # close a Meeting without items, this was generating a bug
        self._removeConfigObjectsFor(cfg)
        meeting = self.create('Meeting', date=datetime(2020, 1, 15))
        self.closeMeeting(meeting)

    def test_pm_CanNotDeactivateConfigUsedInAnotherConfig(self):
        """A MeetingConfig will not be deactivated if used in another
           MeetingConfig.meetingConfigsToCloneTo."""
        cfg = self.meetingConfig
        cfg2 = self.meetingConfig2
        self.changeUser('siteadmin')
        # add special characters into cfg/cfg2 titles
        cfg.setTitle(cfg.Title() + "hé")
        cfg2.setTitle(cfg.Title() + "hé")
        self.assertEqual(cfg.meeting_configs_to_clone_to[0]['meeting_config'],
                         cfg2.getId())
        self.assertEqual(api.content.get_state(cfg2), 'active')
        # can not be deactivated
        with self.assertRaises(WorkflowException) as cm:
            self.do(cfg2, 'deactivate')
        self.assertEqual(
            translate(str(cm.exception.args[0])),
            u'Can not disable a meeting configuration used in another, '
            'please check field "Meeting configs to clone items to" in meeting configuration "%s"!'
            % safe_unicode(cfg.Title()))
        # still 'active'
        self.assertEqual(api.content.get_state(cfg2), 'active')
        # make it deactivable
        cfg.meeting_configs_to_clone_to = ()
        self.do(cfg2, 'deactivate')
        self.assertEqual(api.content.get_state(cfg2), 'inactive')

    def test_pm_Show_meeting_manager_reserved_field(self):
        """This condition is protecting some fields that should only be
           viewable by MeetingManagers."""
        cfg = self.meetingConfig
        self.changeUser('pmManager')
        # a reserved field is shown if used
        usedMeetingAttrs = cfg.used_meeting_attributes
        self.assertFalse('a_meeting_field' in usedMeetingAttrs)
        self.assertFalse(cfg.show_meeting_manager_reserved_field('a_meeting_field'))
        cfg.used_meeting_attributes = usedMeetingAttrs + ('a_meeting_field',)
        self.assertTrue(cfg.show_meeting_manager_reserved_field('a_meeting_field'))
        # not viewable by non MeetingManagers
        self.changeUser('pmCreator1')
        self.assertFalse(cfg.show_meeting_manager_reserved_field('a_meeting_field'))

    def test_pm_Validate_usedMeetingAttributes(self):
        """Check the MeetingConfig.usedMeetingAttributes validate method."""
        cfg = self.meetingConfig
        self.changeUser('pmManager')
        self.assertFalse(cfg.validate_usedMeetingAttributes([]))
        incompatible_values = {"assembly": "attendees",
                               "signatures": "signatories",
                               "committees_assembly": "committees_attendees",
                               "committees_signatures": "committees_signatories"}
        for k, v in incompatible_values.items():
            self.assertTrue(cfg.validate_usedMeetingAttributes([k, v]))
        required_values = {"assembly": ["assembly_excused", "assembly_absents"],
                           "attendees": ["excused", "absents"],
                           "committees": [v for v in get_vocab_values(
                               cfg, 'plonemeeting.core.vocabularies.used_meeting_attributes_vocabulary')
                               if v.startswith("committees_") and
                               v not in ('committees_observations', )]}
        for k, values in required_values.items():
            for v in values:
                self.assertTrue(cfg.validate_usedMeetingAttributes([v]))

    def test_pm_Validate_committees_not_removable_when_used(self):
        """Check that when used on a meeting or on an item, a committee may not
           be removed from the MeetingConfig.committees."""
        cfg = self.meetingConfig
        self._enableField("committees", related_to='Meeting')
        self.changeUser('pmManager')
        # Meeting
        meeting = self.create('Meeting', committees=default_committees(DefaultData(cfg)))
        cfg_committees = cfg.getCommittees()
        self.assertFalse(cfg.validate_committees(cfg_committees))
        self.assertTrue(cfg.validate_committees([cfg_committees[1]]))
        self.deleteAsManager(meeting.UID())

        # MeetingItem
        item = self.create('MeetingItem', committees=[cfg_committees[0]['row_id']])
        self.assertFalse(cfg.validate_committees(cfg_committees))
        self.assertTrue(cfg.validate_committees([cfg_committees[1]]))
        # supplement, second committee cfg has a supplement
        item.committees = ["{0}__suppl__1".format(cfg_committees[1]['row_id'])]
        item.reindexObject(idxs=["committees_index"])
        self.assertFalse(cfg.validate_committees(cfg_committees))
        self.assertTrue(cfg.validate_committees([cfg_committees[0]]))

    def test_pm_Validate_committees_values(self):
        """Can not define values in column "auto_from" and in column "using_groups"."""
        cfg = self.meetingConfig
        self.changeUser('pmManager')
        # "using_groups" alone
        cfg_committees = cfg.getCommittees()
        cfg_committees[0]['using_groups'] = [self.vendors_uid]
        self.assertFalse(cfg.validate_committees([cfg_committees[0]]))
        # "auto_from" alone
        cfg_committees[1]['auto_from'] = ["proposing_group__" + self.vendors_uid]
        self.assertFalse(cfg.validate_committees([cfg_committees[1]]))
        # fails when used together
        self.assertTrue(cfg_committees)
        # adding new values
        cfg.setCommittees([])
        cfg_committees[0]['row_id'] = ''
        cfg_committees[1]['row_id'] = ''
        cfg_committees[0]['using_groups'] = []
        cfg.validate_committees(cfg_committees)

    def test_pm_Validate_committees_orderedCommitteeContacts(self):
        """If a value in default_attendees/default_signatories is removed
           from orderedCommitteeContacts it must be unselected."""
        cfg = self.meetingConfig
        cfg.ordered_committee_contacts = (self.hp1_uid, self.hp2_uid)
        self.changeUser('pmManager')
        cfg_committees = cfg.getCommittees()
        cfg_committees[0]['default_attendees'] = [self.hp1_uid]
        cfg_committees[0]['default_signatories'] = [self.hp2_uid]
        self.assertFalse(cfg.validate_committees(cfg_committees))
        # removing a value used for default_attendees or default_signatories fails
        cfg.ordered_committee_contacts = (self.hp1_uid,)
        self.assertTrue(cfg_committees)
        cfg.ordered_committee_contacts = (self.hp2_uid,)
        self.assertTrue(cfg_committees)
        # except if no more used
        cfg_committees[0]['default_attendees'] = []
        self.assertFalse(cfg.validate_committees(cfg_committees))

    def test_pm_Validate_committees_enable_editors(self):
        """When enable_editors=="1" a Plone group is created and
           config will be removable/disablable if Plone group is empty."""
        cfg = self.meetingConfig
        self._enableField("committees", related_to='Meeting')
        self.changeUser('siteadmin')
        committees = cfg.getCommittees()
        # no Plone group for row 0
        plone_group_id = get_plone_group_id(cfg.getId(), committees[0]['row_id'])
        self.assertIsNone(api.group.get(plone_group_id))
        committees[0]['enable_editors'] = "1"
        cfg.setCommittees(committees)
        notify(ObjectModifiedEvent(cfg))
        # a Plone group is created
        group = api.group.get(plone_group_id)
        self.assertTrue(group)
        # add a user to the group so config is not removable
        group.addMember('pmManager')
        # enable_editors can not be set to "0"
        committees[0]['enable_editors'] = "0"
        self.assertTrue(cfg.validate_committees(committees))
        committees[0]['enable_editors'] = "1"
        self.assertFalse(cfg.validate_committees(committees))
        # row can not be removed
        self.assertTrue(cfg.validate_committees([committees[1]]))
        # if group empty, then config me be disabled or line removed
        group.removeMember('pmManager')
        committees[0]['enable_editors'] = "0"
        self.assertFalse(cfg.validate_committees(committees))
        self.assertFalse(cfg.validate_committees([committees[1]]))

    def test_pm_Validate_defaultPollType(self):
        """Test the MeetingConfig.defaultPollType validator,
           selected defaultPollType must be among MeetingConfig.usedPollTypes."""
        cfg = self.meetingConfig
        self.changeUser('siteadmin')
        self.assertEqual(cfg.used_poll_types,
                         ('freehand', 'no_vote', 'secret', 'secret_separated'))
        self.assertFalse(cfg.validate_defaultPollType('secret_separated'))
        self.assertEqual(cfg.validate_defaultPollType('out_loud'),
                         u'error_default_poll_type_must_be_among_used_poll_types')
        # case we are removing 'secret_separated' when editing MeetingConfig
        data = {'used_poll_types': ['freehand', 'no_vote', 'secret']}
        self.assertFalse(cfg.validate_defaultPollType('freehand', data))
        self.assertEqual(cfg.validate_defaultPollType('secret_separated', data),
                         u'error_default_poll_type_must_be_among_used_poll_types')

    def test_pm_Validate_firstLinkedVoteUsedVoteValues(self):
        """Test the MeetingConfig.firstLinkedVoteUsedVoteValues validator,
           selected values must be among MeetingConfig.usedVoteValues."""
        cfg = self.meetingConfig
        self.changeUser('siteadmin')
        self.assertEqual(cfg.getUsedVoteValues(), ('yes', 'no', 'abstain'))
        self.assertFalse(cfg.validate_firstLinkedVoteUsedVoteValues(('no', 'abstain')))
        self.assertEqual(
            cfg.validate_firstLinkedVoteUsedVoteValues(('does_not_vote', )),
            u'error_first_linked_vote_used_vote_values_must_be_among_used_vote_values')
        # case we are removing 'abstain' when editing MeetingConfig
        data = {'used_vote_values': ['yes', 'no']}
        self.assertFalse(cfg.validate_firstLinkedVoteUsedVoteValues(('no', ), data))
        self.assertEqual(
            cfg.validate_firstLinkedVoteUsedVoteValues(('no', 'abstain'), data),
            u'error_first_linked_vote_used_vote_values_must_be_among_used_vote_values')

    def test_pm_Validate_nextLinkedVotesUsedVoteValues(self):
        """Test the MeetingConfig.nexttLinkedVotesUsedVoteValues validator,
           selected values must be among MeetingConfig.usedVoteValues."""
        cfg = self.meetingConfig
        self.changeUser('siteadmin')
        self.assertEqual(cfg.getUsedVoteValues(), ('yes', 'no', 'abstain'))
        self.assertFalse(cfg.validate_nextLinkedVotesUsedVoteValues(('yes', )))
        self.assertEqual(
            cfg.validate_nextLinkedVotesUsedVoteValues(('does_not_vote', 'yes', )),
            u'error_next_linked_votes_used_vote_values_must_be_among_used_vote_values')
        # case we are removing 'abstain' when editing MeetingConfig
        data = {'used_vote_values': ['yes', 'no']}
        self.assertFalse(cfg.validate_nextLinkedVotesUsedVoteValues(('yes', ), data))
        self.assertEqual(
            cfg.validate_nextLinkedVotesUsedVoteValues(('yes', 'abstain'), data),
            u'error_next_linked_votes_used_vote_values_must_be_among_used_vote_values')

    def test_pm_ConfigEditAndView(self):
        """Just call the edit and view to check it is displayed correctly."""
        cfg = self.meetingConfig
        if IDexterityContent.providedBy(cfg):
            # DX: AT-specific Schemata/base_view/base_edit not applicable
            return
        self.changeUser('siteadmin')
        fieldsets = cfg.Schemata().keys()
        for fieldset in fieldsets:
            self.request.set('pageName', fieldset)
            self.assertTrue(cfg.restrictedTraverse('base_view')())
        for fieldset in fieldsets:
            self.request.set('fieldset', fieldset)
            self.assertTrue(cfg.restrictedTraverse('base_edit')())

    def test_pm_Validate_mailItemEvents(self):
        """Some notifications may not be selected together."""
        cfg = self.meetingConfig
        self.assertFalse(cfg.validate_mailItemEvents(''))
        self.assertFalse(cfg.validate_mailItemEvents(['']))
        self.assertFalse(cfg.validate_mailItemEvents(
            ["item_state_changed_validate", "itemPresentedOwner"]))
        # conflict between "adviceToGive" and "adviceToGiveByUser"
        self.assertEqual(cfg.validate_mailItemEvents(
            ["adviceToGive", "adviceToGiveByUser"]),
            u'Notifications "An advice needs to be given on an item '
            u'(notify users able to add advice), An advice needs to '
            u'be given on an item (notify users of advisers group '
            u'selected on item or the users able to add advice)" '
            u'may not be selected together.')

    def test_pm_ListSelectableAdvisers(self):
        """Vocabulary used for MeetingConfig.selectableAdvisers
           and Meetingconfig.selectableAdviserUsers fields."""
        cfg = self.meetingConfig
        self.changeUser("siteadmin")
        self._select_organization(self.endUsers_uid)
        self.assertListEqual(
            cfg.listSelectableAdvisers().keys(),
            [self.developers_uid, self.endUsers_uid, self.vendors_uid])
        # restrict _advisers to developers and vendors
        select_org_for_function(self.developers_uid, "advisers")
        select_org_for_function(self.vendors_uid, "advisers")
        # endUsers no more in selectable advisers
        self.assertListEqual(
            cfg.listSelectableAdvisers().keys(),
            [self.developers_uid, self.vendors_uid])

    def test_pm_GetCategories(self):
        """Test the MeetingConfig.getCategories method
           especially because it is ram.cached."""
        cfg = self.meetingConfig
        cfg2 = self.meetingConfig2
        self.changeUser('pmManager')
        # onlySelectable=True by default
        cfg_cat_ids = [cat.getId() for cat in cfg.getCategories()]
        cfg2_cat_ids = [cat.getId() for cat in cfg2.getCategories()]
        # categories are not enabled in cfg
        self.assertFalse('category' in cfg.used_item_attributes)
        self.assertFalse(cfg_cat_ids)
        self._enableField('category', reload=True)
        self.assertTrue('category' in cfg.used_item_attributes)
        cfg_cat_ids = [cat.getId() for cat in cfg.getCategories()]
        self.assertEqual(cfg_cat_ids,
                         ['development', 'research', 'events'])
        self.assertEqual(cfg2_cat_ids,
                         ['deployment', 'maintenance', 'development',
                          'events', 'research', 'projects'])
        # onlySelectable=False, returned even if not enabled
        self._enableField('category', enable=False, reload=True)
        self.assertFalse('category' in cfg.used_item_attributes)
        cfg_cat_ids = [cat.getId() for cat in cfg.getCategories(onlySelectable=False)]
        cfg2_cat_ids = [cat.getId() for cat in cfg2.getCategories(onlySelectable=False)]
        self.assertEqual(cfg_cat_ids,
                         ['development', 'research', 'events'])
        self.assertEqual(cfg2_cat_ids,
                         ['deployment', 'maintenance', 'development',
                          'events', 'research', 'projects', 'marketing', 'subproducts'])

    def test_pm_ConfigRelatedPloneGroupsLocalRoles(self):
        """Some local_roles are given to Plone groups related to the MeetingConfig
           (_meetingmanagers, _powerobservers, ...)."""
        self.changeUser('siteadmin')
        cfg_id = "newcfg1"
        # check also that if a Plone group already exists, it's local_roles are set
        plone_group_id = "{0}_{1}".format(cfg_id, MEETINGMANAGERS_GROUP_SUFFIX)
        was_created = createOrUpdatePloneGroup(
            groupId=plone_group_id,
            groupTitle="Cfg1 (Meeting managers)",
            groupSuffix=MEETINGMANAGERS_GROUP_SUFFIX)
        self.assertTrue(was_created)
        self.assertTrue(plone_group_id in self.portal.portal_groups.listGroupIds())
        new_cfg = self.create('MeetingConfig', id=cfg_id, shortName=cfg_id)
        new_cfg_id = new_cfg.getId()
        self.assertEqual(new_cfg_id, cfg_id)
        self.assertTrue(plone_group_id in self.portal.contacts.__ac_local_roles__)
        self.assertTrue(plone_group_id in self.tool.__ac_local_roles__)

    def test_pm_ItemTemplatesManagersMayEditMeetingManagersReservedFields(self):
        """Make sure itemtemplates managers may edit MeetingManagers reserved
           fields on the item, like for example the "checklist" field."""
        self._enableField('text_check_list', enable=False)
        self.changeUser('templatemanager1')
        template = self.meetingConfig.itemtemplates.template1
        self.assertFalse(template.attribute_is_used('text_check_list'))
        self.assertFalse(template.showMeetingManagerReservedField('text_check_list'))
        self._enableField('text_check_list')
        self.assertTrue(template.attribute_is_used('text_check_list'))
        self.assertTrue(template.showMeetingManagerReservedField('text_check_list'))
        # with a RichText field
        self._enableField('notes')
        self.assertTrue(template.attribute_is_used('notes'))
        self.assertTrue(template.showMeetingManagerReservedField('notes'))
        self.assertTrue(template.mayQuickEdit('notes'))
        # but it does not have access on a real item
        self._addPrincipalToGroup(self.member.id, self.developers_creators)
        item = self.create('MeetingItem')
        self.assertTrue(item.attribute_is_used('text_check_list'))
        self.assertFalse(item.showMeetingManagerReservedField('text_check_list'))
        self.assertTrue(item.attribute_is_used('notes'))
        self.assertFalse(item.mayQuickEdit('notes'))

    def test_pm_WFAttrsConstantsComplete(self):
        """Every field or datagrid column that uses an item or meeting state or
           transition vocabulary is in ITEM_WF_STATE_ATTRS,
           ITEM_WF_TRANSITION_ATTRS, MEETING_WF_STATE_ATTRS or
           MEETING_WF_TRANSITION_ATTRS."""
        def _dx_attrs(attrs):
            return ['/'.join([_at_to_dx(attr.split('/')[0])] + attr.split('/')[1:])
                    for attr in attrs]
        vocab_prefix = 'plonemeeting.core.vocabularies.'
        vocab_to_attrs = {
            'item_states_vocabulary': _dx_attrs(ITEM_WF_STATE_ATTRS),
            'item_auto_sent_to_other_mc_states_vocabulary': _dx_attrs(ITEM_WF_STATE_ATTRS),
            'meeting_states_vocabulary': _dx_attrs(MEETING_WF_STATE_ATTRS),
            'item_transitions_vocabulary': _dx_attrs(ITEM_WF_TRANSITION_ATTRS),
            'executable_item_actions_vocabulary': _dx_attrs(ITEM_WF_TRANSITION_ATTRS),
            'item_events_vocabulary': _dx_attrs(ITEM_WF_TRANSITION_ATTRS),
            'meeting_transitions_vocabulary': _dx_attrs(MEETING_WF_TRANSITION_ATTRS),
            'meeting_events_vocabulary': _dx_attrs(MEETING_WF_TRANSITION_ATTRS),
            'all_transitions_vocabulary': _dx_attrs(
                ITEM_WF_TRANSITION_ATTRS + MEETING_WF_TRANSITION_ATTRS)}

        def _vocab_name(field):
            field = getattr(field, 'value_type', None) or field
            return getattr(field, 'vocabularyName', None)

        checked = []
        for field_name, field in getFieldsInOrder(IMeetingConfig):
            row_schema = getattr(getattr(field, 'value_type', None), 'schema', None)
            if row_schema is not None:
                candidates = [('{0}/{1}'.format(field_name, col_name), _vocab_name(column))
                              for col_name, column in getFieldsInOrder(row_schema)]
            else:
                candidates = [(field_name, _vocab_name(field))]
            for attr, vocab in candidates:
                if not vocab or not vocab.startswith(vocab_prefix):
                    continue
                vocab = vocab[len(vocab_prefix):]
                if vocab in vocab_to_attrs:
                    checked.append(attr)
                    self.assertTrue(attr in vocab_to_attrs[vocab],
                                    '"{0}" using vocabulary "{1}" is not listed'.format(attr, vocab))
        # the test really checked something
        self.assertTrue('item_restricted_copy_groups_states' in checked)
        self.assertTrue('labels_config/view_states' in checked)
        self.assertTrue('power_observers/meeting_states' in checked)

    def test_pm_CheckWFUsedInConfigStateFields(self):
        """MeetingConfig._check_wf_used_in_config compares the complete state id
           in a state field, and checks every state field and state column."""
        cfg = self.meetingConfig
        self.changeUser('siteadmin')
        # no state field uses a state
        for attr in ITEM_WF_STATE_ATTRS + MEETING_WF_STATE_ATTRS:
            field_name = _at_to_dx(attr.split('/')[0])
            if '/' in attr:
                rows = deepcopy(getattr(cfg, field_name) or [])
                for row in rows:
                    row[attr.split('/')[1]] = []
                setattr(cfg, field_name, rows)
            else:
                setattr(cfg, field_name, [])
        self.assertIsNone(cfg._check_wf_used_in_config(removed_or_disabled_states=['accepted']))

        item_wf = cfg.getItemWorkflow(True)

        def _error(field_label_msgid):
            return translate(
                'state_or_transition_can_not_be_removed_in_use_config',
                domain='PloneMeeting',
                mapping={
                    'state_or_transition': translate(
                        safe_unicode(item_wf.states['accepted'].title),
                        domain="plone",
                        context=self.request),
                    'cfg_field_name': translate(
                        field_label_msgid,
                        domain='PloneMeeting',
                        context=self.request)},
                context=self.request)

        # a state that contains the removed state id is not in use
        if self._check_wfa_available(['accepted_out_of_meeting']):
            self._activate_wfas(('accepted_out_of_meeting', ))
            item_wf = cfg.getItemWorkflow(True)
            cfg.item_copy_groups_states = ['accepted_out_of_meeting']
            self.assertIsNone(cfg._check_wf_used_in_config(removed_or_disabled_states=['accepted']))
            cfg.item_copy_groups_states = ['accepted']
            self.assertEqual(cfg._check_wf_used_in_config(removed_or_disabled_states=['accepted']),
                             _error('PloneMeeting_label_itemCopyGroupsStates'))
            cfg.item_copy_groups_states = []
        # restricted copy groups states
        cfg.item_restricted_copy_groups_states = ['accepted']
        self.assertEqual(cfg._check_wf_used_in_config(removed_or_disabled_states=['accepted']),
                         _error('PloneMeeting_label_itemRestrictedCopyGroupsStates'))
        cfg.item_restricted_copy_groups_states = []
        # states columns of labels_config
        for col_name in ('view_states', 'edit_states'):
            rows = deepcopy(cfg.labels_config)
            rows[0][col_name] = ['accepted']
            cfg.labels_config = rows
            self.assertEqual(cfg._check_wf_used_in_config(removed_or_disabled_states=['accepted']),
                             _error('PloneMeeting_label_labelsConfig'))
            rows[0][col_name] = []
            cfg.labels_config = rows
        self.assertIsNone(cfg._check_wf_used_in_config(removed_or_disabled_states=['accepted']))

    def test_pm_UsingGroupsMeetingAccess(self):
        """Make sure when MeetingConfig.usingGroups is defined that user does not
           have access to the meetings as it will automatically use the
           MEETING_REMOVE_MOG_WFA WFA adaptation and update
           existing meetings created before defining the usingGroups."""
        cfg = self.meetingConfig
        # test without usingGroups then enable it
        self.changeUser('pmManager')
        meeting = self.create('Meeting')
        self.changeUser('pmCreator1')
        self.assertTrue(self.hasPermission(View, meeting))
        self.assertFalse(MEETING_REMOVE_MOG_WFA in cfg.wf_adaptations)
        # enable usingGroups
        # empty value '' is ignored
        self.changeUser('siteadmin')
        cfg.setUsingGroups([''])
        notify(ObjectModifiedEvent(cfg))
        self.changeUser('pmCreator1')
        # still no access as only '' was given
        self.assertTrue(self.hasPermission(View, meeting))
        self.assertFalse(MEETING_REMOVE_MOG_WFA in cfg.wf_adaptations)
        # now with correct values
        self.changeUser('siteadmin')
        cfg.setUsingGroups((self.vendors_uid, ))
        notify(ObjectModifiedEvent(cfg))
        self.changeUser('pmCreator1')
        self.assertFalse(self.hasPermission(View, meeting))
        self.assertTrue(MEETING_REMOVE_MOG_WFA in cfg.wf_adaptations)
        # give access to developers
        self.changeUser('siteadmin')
        cfg.setUsingGroups((self.vendors_uid, self.developers_uid))
        notify(ObjectModifiedEvent(cfg))
        self.changeUser('pmCreator1')
        self.assertTrue(self.hasPermission(View, meeting))
        self.assertEqual(
            cfg.wf_adaptations.count(MEETING_REMOVE_MOG_WFA), 1)
        # disable usingGroups
        # empty value '' is ignored
        self.changeUser('siteadmin')
        cfg.setUsingGroups([''])
        notify(ObjectModifiedEvent(cfg))
        self.changeUser('pmCreator1')
        self.assertTrue(self.hasPermission(View, meeting))
        self.assertFalse(MEETING_REMOVE_MOG_WFA in cfg.wf_adaptations)

    def test_pm_UsingGroupsEditForm(self):
        """The config edit form enables or disables the MEETING_REMOVE_MOG_WFA
           WFA when 'using_groups' changes, and updates the meetings access,
           also when the WFA stays enabled."""
        cfg = self.meetingConfig
        self.changeUser('pmManager')
        meeting = self.create('Meeting')
        self.changeUser('pmCreator1')
        self.assertTrue(self.hasPermission(View, meeting))

        def _save(value):
            self.changeUser('siteadmin')
            form = cfg.restrictedTraverse('@@edit').form_instance
            form.update()
            ILockable(cfg).unlock()
            fields = list(form.fields.keys())
            for group in form.groups:
                fields += list(group.fields.keys())
            self.assertTrue('using_groups' in fields)
            form.applyChanges({'using_groups': value})
            self.changeUser('pmCreator1')

        _save([self.vendors_uid])
        self.assertTrue(MEETING_REMOVE_MOG_WFA in cfg.wf_adaptations)
        self.assertFalse(self.hasPermission(View, meeting))
        # the WFA stays enabled, the meeting access follows using_groups
        _save([self.vendors_uid, self.developers_uid])
        self.assertEqual(cfg.wf_adaptations.count(MEETING_REMOVE_MOG_WFA), 1)
        self.assertTrue(self.hasPermission(View, meeting))
        _save([self.vendors_uid])
        self.assertFalse(self.hasPermission(View, meeting))
        # disable using_groups
        _save([])
        self.assertFalse(MEETING_REMOVE_MOG_WFA in cfg.wf_adaptations)
        self.assertTrue(self.hasPermission(View, meeting))

    def _edit_form(self, cfg):
        """Return the updated edit form of p_cfg."""
        form = cfg.restrictedTraverse('@@edit').form_instance
        form.update()
        # the form locks the config
        ILockable(cfg).unlock()
        return form

    def _post_back_edit_form(self, cfg):
        """Put in the request the data that a browser posts for the edit form
           of p_cfg when the user changes nothing."""
        # the form shows the values of the request
        self.request.form.clear()
        return self._post_back_form(self._edit_form(cfg))

    def _edit_form_widgets(self, form):
        """Return the widgets of p_form and of its fieldsets, by field name."""
        widgets = {}
        for group in [form] + list(form.groups):
            widgets.update(group.widgets)
        return widgets

    def _stored_values(self, cfg, form):
        """Return the comparable stored value of every field of p_cfg.
           A tuple and a list are the same value. The order of the values
           of a checkbox field or of a column of a data grid has no meaning."""
        def comparable(value, in_row=False):
            if isinstance(value, (list, tuple)):
                values = [comparable(v) for v in value]
                return sorted(values) if in_row else values
            if isinstance(value, dict):
                return dict((k, comparable(v, in_row=True)) for k, v in value.items())
            return value

        widgets = self._edit_form_widgets(form)
        res = {}
        for name in getFieldNames(IMeetingConfig):
            value = comparable(deepcopy(getattr(cfg, name)))
            if widgets[name].__class__.__name__ == 'CheckBoxWidget':
                value = sorted(value)
            res[name] = value
        return res

    def test_pm_EditFormSaveWithoutChange(self):
        """A save of the edit form without change does not change a stored
           value and does not fail, with rows in the data grids."""
        cfg = self.meetingConfig
        self.changeUser('siteadmin')
        cfg.setCustomAdvisers([
            {'row_id': 'unique_id_123',
             'org': self.vendors_uid,
             'gives_auto_advice_on': '',
             'gives_auto_advice_on_help_message': '',
             'for_item_created_from': '2012/01/01',
             'for_item_created_until': '',
             'delay': '10',
             'delay_left_alert': '4',
             'delay_label': 'Delay label',
             'available_on': '',
             'is_linked_to_previous_row': '0',
             'is_delay_calendar_days': '0'},
            {'row_id': 'unique_id_456',
             'org': self.developers_uid,
             'gives_auto_advice_on': 'python: False',
             'gives_auto_advice_on_help_message': 'Help message',
             'for_item_created_from': '2012/01/01',
             'for_item_created_until': '',
             'delay': '',
             'delay_left_alert': '',
             'delay_label': '',
             'available_on': '',
             'is_linked_to_previous_row': '0',
             'is_delay_calendar_days': '0'}])
        # A stored value that the vocabulary of a column does not offer is kept: a meeting
        # transition and a state that the workflows do not have, a suffix that is not enabled.
        rows = [dict(row) for row in cfg.on_meeting_transition_item_action_to_execute]
        rows[0]['meeting_transition'] = 'unknown_transition'
        cfg.on_meeting_transition_item_action_to_execute = rows
        power_observers = deepcopy(cfg.power_observers)
        power_observers[0]['item_states'] = ['itemcreated', 'unknown_state']
        cfg.power_observers = power_observers
        labels_config = deepcopy(cfg.labels_config)
        labels_config[0]['edit_groups'] = ['configgroup_meetingmanagers',
                                           'suffix_proposing_group_unknown']
        cfg.labels_config = labels_config
        # an empty text field whose schema default is not empty stays empty
        self.assertTrue(IMeetingConfig['assembly'].default)
        cfg.assembly = u''
        for name in ('custom_advisers', 'power_observers', 'committees', 'labels_config',
                     'inserting_methods_on_add_item', 'list_types', 'meeting_configs_to_clone_to',
                     'item_wf_validation_levels', 'on_meeting_transition_item_action_to_execute',
                     'item_fields_config'):
            self.assertTrue(getattr(cfg, name), name)
        form = self._edit_form(cfg)
        before = self._stored_values(cfg, form)
        self._post_back_form(form)
        self._save_edit_form(cfg)
        after = self._stored_values(cfg, form)
        self.assertEqual(
            dict((name, (before[name], after[name])) for name in before if before[name] != after[name]),
            {})

    def test_pm_EditFormDataGridRowWithoutEveryColumn(self):
        """A stored row of a data grid can have no value for a column, a profile
           gives such rows. The edit form shows an empty cell and saves ''."""
        cfg = self.meetingConfig
        self.changeUser('siteadmin')
        cfg.custom_advisers = [
            {'row_id': 'unique_id_123',
             'org': self.vendors_uid,
             'gives_auto_advice_on': 'python: True',
             'for_item_created_from': '2012/01/01',
             'is_linked_to_previous_row': '0'}]
        self._post_back_edit_form(cfg)
        self.assertEqual(
            self.request.form['form.widgets.custom_advisers.0.widgets.available_on'], u'')
        self._save_edit_form(cfg)
        self.assertEqual(
            cfg.custom_advisers,
            [{'row_id': 'unique_id_123',
              'org': self.vendors_uid,
              'gives_auto_advice_on': 'python: True',
              'gives_auto_advice_on_help_message': '',
              'for_item_created_from': '2012/01/01',
              'for_item_created_until': '',
              'delay': '',
              'delay_left_alert': '',
              'delay_label': '',
              'is_delay_calendar_days': None,
              'available_on': '',
              'is_linked_to_previous_row': '0'}])

    def test_pm_EditFormDataGridCellsUseTheConfig(self):
        """The cells of a data grid of the edit form get the MeetingConfig:
           a column with a vocabulary offers its values and shows the stored value."""
        cfg = self.meetingConfig
        self.changeUser('siteadmin')
        widgets = self._edit_form_widgets(self._edit_form(cfg))
        # a column with one value
        cell = widgets['inserting_methods_on_add_item'].widgets[0].widgets['inserting_method']
        self.assertTrue('at_the_end' in [term.token for term in cell.terms])
        self.assertEqual(cell.value, [cfg.inserting_methods_on_add_item[0]['inserting_method']])
        # a column with several values
        cell = widgets['power_observers'].widgets[0].widgets['item_states']
        self.assertTrue(cfg.power_observers[0]['item_states'])
        self.assertEqual(sorted(cell.value), sorted(cfg.power_observers[0]['item_states']))
        # the template row of a new line offers the values too
        cell = widgets['inserting_methods_on_add_item'].widgets[-1].widgets['inserting_method']
        self.assertTrue('at_the_end' in [term.token for term in cell.terms])

    def test_pm_DataGridColumnVocabulariesOfferTheStoredValues(self):
        """The vocabulary of the number of supplements of a committee starts at 0.
           The vocabulary of the labels config offers the default configuration '*'."""
        cfg = self.meetingConfig
        self.changeUser('siteadmin')
        self.assertEqual(
            get_vocab_values(cfg, 'plonemeeting.core.vocabularies.numbers_from_zero_vocabulary'),
            [str(number) for number in range(11)])
        vocab = get_vocab(cfg, 'plonemeeting.core.vocabularies.configftwlabelsvocabulary')
        self.assertEqual([term.token for term in vocab][0], '*')
        self.assertEqual(vocab.getTerm('*').token, '*')
        self.assertEqual(vocab.getTermByToken('*').value, '*')
        self.assertTrue(vocab.getTerm('*').title.endswith(u' (*)'))
        self.assertFalse(vocab.getTerm('*').title.startswith(u"b'"))

    def _add_grid_row(self, grid, **cells):
        """Add a row to the data grid p_grid in the posted data of the request,
           like the grid does it from its template row."""
        prefix = 'form.widgets.{0}.'.format(grid)
        count = int(self.request.form[prefix + 'count'])
        for key, value in list(self.request.form.items()):
            if key.startswith(prefix + 'TT.') or key == prefix + 'TT-empty-marker':
                self.request.form[key.replace(prefix + 'TT', '{0}{1}'.format(prefix, count), 1)] = value
        for cell, value in cells.items():
            self.request.form['{0}{1}.widgets.{2}'.format(prefix, count, cell)] = value
        self.request.form[prefix + 'count'] = str(count + 1)

    def _save_edit_form(self, cfg):
        """Save the edit form of p_cfg with the posted data of the request."""
        form = self._edit_form(cfg)
        data, errors = form.extractData()
        self.assertEqual([(error.widget.__name__, error.message) for error in errors], [])
        form.applyChanges(data)

    def test_pm_EditFormDataGridRowIds(self):
        """The edit form keeps the 'row_id' of the rows of a data grid.
           A new row gets a 'row_id' and a new power observer gets its Plone group.
           The Plone group of a removed power observer is removed."""
        cfg = self.meetingConfig
        cfg_id = cfg.getId()
        self.changeUser('siteadmin')
        cfg.setCustomAdvisers([
            {'row_id': 'unique_id_123',
             'org': self.vendors_uid,
             'gives_auto_advice_on': '',
             'gives_auto_advice_on_help_message': '',
             'for_item_created_from': '2012/01/01',
             'for_item_created_until': '',
             'delay': '10',
             'delay_left_alert': '',
             'delay_label': '',
             'available_on': '',
             'is_linked_to_previous_row': '0',
             'is_delay_calendar_days': '0'}])
        power_observer_ids = [row['row_id'] for row in cfg.power_observers]
        committee_ids = [row['row_id'] for row in cfg.committees]
        self._post_back_edit_form(cfg)
        self._add_grid_row('power_observers', label=u'New observers')
        self._add_grid_row('committees', label=u'New committee', enabled=['1'],
                           enable_editors=['0'], supplements=['0'])
        self._add_grid_row('custom_advisers', org=[self.developers_uid], delay=u'5',
                           for_item_created_from=u'2020/01/01',
                           is_linked_to_previous_row=['0'], is_delay_calendar_days=['0'])
        self._save_edit_form(cfg)
        # the rows keep their id, the new rows have an id
        self.assertEqual([row['row_id'] for row in cfg.power_observers][:-1], power_observer_ids)
        self.assertEqual([row['row_id'] for row in cfg.committees][:-1], committee_ids)
        self.assertEqual(cfg.custom_advisers[0]['row_id'], 'unique_id_123')
        new_power_observer_id = cfg.power_observers[-1]['row_id']
        self.assertTrue(new_power_observer_id.startswith('powerobservers_'))
        self.assertTrue(cfg.committees[-1]['row_id'].startswith('committee_'))
        self.assertTrue(cfg.custom_advisers[-1]['row_id'])
        self.assertEqual(len(set(row['row_id'] for row in cfg.custom_advisers)), 2)
        # the new power observer has its Plone group
        plone_group_id = get_plone_group_id(cfg_id, new_power_observer_id)
        self.assertTrue(api.group.get(plone_group_id))
        # remove the new power observer
        self._post_back_edit_form(cfg)
        self.request.form['form.widgets.power_observers.count'] = str(len(power_observer_ids))
        self._save_edit_form(cfg)
        self.assertEqual([row['row_id'] for row in cfg.power_observers], power_observer_ids)
        self.assertIsNone(api.group.get(plone_group_id))

    def _edit_form_errors(self, cfg):
        """Return the error messages of the edit form of p_cfg for the posted
           data of the request, by field name."""
        errors = {}
        for error in self._edit_form(cfg).extractData()[1]:
            errors.setdefault(error.widget.__name__, []).append(
                translate(error.message, context=self.request))
        return errors

    def _post_grid_cell(self, cfg, grid, column, value, **row_filter):
        """Put p_value in the posted data of the request for the cell p_column of
           the row of the data grid p_grid that has the stored values of p_row_filter."""
        (key, expected), = row_filter.items()
        index = [row[key] for row in getattr(cfg, grid)].index(expected)
        self.request.form['form.widgets.{0}.{1}.widgets.{2}'.format(grid, index, column)] = value

    def test_pm_EditFormValidatesWFAdaptations(self):
        """The edit form shows the errors of validate_workflowAdaptations on the
           field 'wf_adaptations'."""
        cfg = self.meetingConfig
        self.changeUser('siteadmin')
        self._post_back_edit_form(cfg)
        self.assertEqual(self._edit_form_errors(cfg), {})
        # two adaptations that are in conflict
        self.request.form['form.widgets.wf_adaptations'] = \
            list(cfg.wf_adaptations) + ['no_decide', 'hide_decisions_when_under_writing']
        self.assertEqual(
            self._edit_form_errors(cfg),
            {'wf_adaptations': [translate('wa_conflicts', domain='PloneMeeting', context=self.request)]})
        # one more adaptation
        self.request.form['form.widgets.wf_adaptations'] = \
            list(cfg.wf_adaptations) + ['only_creator_may_delete']
        self.assertEqual(self._edit_form_errors(cfg), {})

    def test_pm_EditFormRefusesToRemoveAWFAdaptationInUse(self):
        """The edit form refuses to remove a workflow adaptation while an item
           is in a state of this adaptation."""
        cfg = self.meetingConfig
        if not self._check_wfa_available(['postpone_next_meeting']):
            return
        self.changeUser('pmManager')
        self._activate_wfas(('postpone_next_meeting', ), keep_existing=True)
        meeting = self.create('Meeting')
        item = self.create('MeetingItem', decision=self.decisionText)
        self.presentItem(item)
        self.decideMeeting(meeting)
        self.do(item, 'postpone_next_meeting')
        self.changeUser('siteadmin')
        self._post_back_edit_form(cfg)
        self.assertEqual(self._edit_form_errors(cfg), {})
        self.request.form['form.widgets.wf_adaptations'] = [
            wfa for wfa in cfg.wf_adaptations if wfa != 'postpone_next_meeting']
        msg = translate(
            'wa_removed_found_elements_error',
            domain='PloneMeeting',
            mapping={
                'wfa': translate('wa_postpone_next_meeting', domain='PloneMeeting', context=self.request),
                'review_state': translate('postponed_next_meeting', domain='plone', context=self.request)},
            context=self.request)
        self.assertEqual(self._edit_form_errors(cfg), {'wf_adaptations': [msg]})

    def test_pm_EditFormChecksWFAdaptationsWhenValidationLevelsChange(self):
        """The edit form checks the unchanged 'wf_adaptations' with the item
           validation levels of the form."""
        cfg = self.meetingConfig
        self._setUpDefaultItemWFValidationLevels(cfg)
        if not self._check_wfa_available(['presented_item_back_to_proposed']):
            return
        self.changeUser('siteadmin')
        self._activate_wfas(('presented_item_back_to_proposed', ), keep_existing=True)
        self._post_back_edit_form(cfg)
        self.assertEqual(self._edit_form_errors(cfg), {})
        # disable the level 'proposed'
        self._post_grid_cell(cfg, 'item_wf_validation_levels', 'enabled', ['0'], state='proposed')
        msg = translate('wa_presented_back_to_wrong_itemWFValidationLevels',
                        domain='PloneMeeting',
                        mapping={'wfa_back_from_title': 'presented_item_back_to_proposed'},
                        context=self.request)
        self.assertEqual(self._edit_form_errors(cfg).get('wf_adaptations'), [msg])

    def test_pm_EditFormValidatesItemWFValidationLevels(self):
        """The edit form shows the errors of validate_itemWFValidationLevels on
           the field 'item_wf_validation_levels': it refuses to disable a level
           while an item is in the state of this level."""
        cfg = self.meetingConfig
        self._setUpDefaultItemWFValidationLevels(cfg)
        self.changeUser('pmManager')
        item = self.create('MeetingItem')
        self.do(item, 'propose')
        self.assertEqual(item.query_state(), 'proposed')
        self.changeUser('siteadmin')
        self._post_back_edit_form(cfg)
        self.assertEqual(self._edit_form_errors(cfg), {})
        self._post_grid_cell(cfg, 'item_wf_validation_levels', 'enabled', ['0'], state='proposed')
        msg = translate('item_wf_val_states_can_not_be_removed_in_use',
                        domain='PloneMeeting',
                        mapping={'item_state': "Proposed", 'item_url': item.absolute_url()},
                        context=self.request)
        self.assertEqual(self._edit_form_errors(cfg).get('item_wf_validation_levels'), [msg])
        # a wrong identifier
        self._post_grid_cell(cfg, 'item_wf_validation_levels', 'enabled', ['1'], state='proposed')
        self._post_grid_cell(cfg, 'item_wf_validation_levels', 'back_transition', u'toProposed', state='proposed')
        msg = translate('item_wf_val_states_back_transition_must_start_with_back',
                        domain='PloneMeeting',
                        context=self.request)
        self.assertEqual(self._edit_form_errors(cfg).get('item_wf_validation_levels'), [msg])

    def test_pm_EditFormValidatesCustomAdvisers(self):
        """The edit form shows the errors of validate_customAdvisers on the
           field 'custom_advisers'. A row needs an organization."""
        cfg = self.meetingConfig
        self.changeUser('siteadmin')
        cfg.setCustomAdvisers([
            {'row_id': 'unique_id_123',
             'org': self.vendors_uid,
             'gives_auto_advice_on': '',
             'gives_auto_advice_on_help_message': '',
             'for_item_created_from': '2012/01/01',
             'for_item_created_until': '',
             'delay': '10',
             'delay_left_alert': '',
             'delay_label': '',
             'available_on': '',
             'is_linked_to_previous_row': '0',
             'is_delay_calendar_days': '0'}])
        self._post_back_edit_form(cfg)
        self.assertEqual(self._edit_form_errors(cfg), {})
        # a delay that is not a number
        self._post_grid_cell(cfg, 'custom_advisers', 'delay', u'ten', row_id='unique_id_123')
        msg = translate('custom_adviser_wrong_delay_format',
                        domain='PloneMeeting',
                        mapping={'groupName': self.vendors.get_full_title()},
                        context=self.request)
        self.assertEqual(self._edit_form_errors(cfg), {'custom_advisers': [msg]})
        self._post_grid_cell(cfg, 'custom_advisers', 'delay', u'12', row_id='unique_id_123')
        self.assertEqual(self._edit_form_errors(cfg), {})
        # a row needs an organization and a value for 'is_linked_to_previous_row':
        # the error is on the cell and on the field
        for column in ('org', 'is_linked_to_previous_row'):
            self._post_back_edit_form(cfg)
            self._post_grid_cell(cfg, 'custom_advisers', column, ['--NOVALUE--'], row_id='unique_id_123')
            form = self._edit_form(cfg)
            errors = form.extractData()[1]
            self.assertEqual([error.widget.__name__ for error in errors], ['custom_advisers'])
            cell = self._edit_form_widgets(form)['custom_advisers'].widgets[0].widgets[column]
            self.assertEqual(cell.error.error.__class__.__name__, 'RequiredMissing')

    def test_pm_EditFormValidatesPowerObservers(self):
        """The edit form shows the errors of validate_powerObservers on the
           field 'power_observers'."""
        cfg = self.meetingConfig
        self.changeUser('siteadmin')
        self._post_back_edit_form(cfg)
        self.assertEqual(self._edit_form_errors(cfg), {})
        # two power observers with the same label
        self._post_grid_cell(cfg, 'power_observers', 'label', cfg.power_observers[0]['label'],
                             row_id=cfg.power_observers[1]['row_id'])
        msg = translate('power_observer_same_label_error', domain='PloneMeeting', context=self.request)
        self.assertEqual(self._edit_form_errors(cfg), {'power_observers': [msg]})
        self._post_grid_cell(cfg, 'power_observers', 'label', u'Other label',
                             row_id=cfg.power_observers[1]['row_id'])
        self.assertEqual(self._edit_form_errors(cfg), {})
        # remove a power observer that the config uses or whose Plone group has members
        plone_group_id = get_plone_group_id(cfg.getId(), cfg.power_observers[-1]['row_id'])
        self.assertTrue(api.group.get(plone_group_id).getMemberIds())
        self.request.form['form.widgets.power_observers.count'] = str(len(cfg.power_observers) - 1)
        errors = self._edit_form_errors(cfg)
        self.assertEqual(list(errors), ['power_observers'])
        self.assertIn(
            errors['power_observers'],
            [[translate(msgid, domain='PloneMeeting', context=self.request)]
             for msgid in ('power_observer_removed_used_in_fields',
                           'power_observer_removed_plone_group_not_empty')])

    def test_pm_EditFormValidatesCommittees(self):
        """The edit form shows the errors of validate_committees on the field
           'committees'. The field is checked with the contacts of the form,
           also when it did not change."""
        cfg = self.meetingConfig
        self._setUpOrderedContacts()
        self.changeUser('siteadmin')
        cfg.ordered_committee_contacts = [self.hp1_uid, self.hp2_uid]
        committees = deepcopy(cfg.getCommittees())
        committees[0]['default_attendees'] = [self.hp1_uid]
        cfg.setCommittees(committees)
        self._post_back_edit_form(cfg)
        self.assertEqual(self._edit_form_errors(cfg), {})
        # remove a contact that a committee uses
        self.request.form['form.widgets.ordered_committee_contacts'] = [self.hp2_uid]
        msg = translate('error_value_removed_used_in_committees_field',
                        domain='PloneMeeting',
                        mapping={'hp_title': self.hp1.get_short_title()},
                        context=self.request)
        self.assertEqual(self._edit_form_errors(cfg), {'committees': [msg]})
        # remove a contact that no committee uses
        self.request.form['form.widgets.ordered_committee_contacts'] = [self.hp1_uid]
        self.assertEqual(self._edit_form_errors(cfg), {})

    def test_pm_EditFormShortName(self):
        """The edit form shows the short name of a config and does not change it.
           The validator of the field refuses the short name of another config."""
        cfg = self.meetingConfig
        short_name = cfg.short_name
        other_short_name = self.meetingConfig2.short_name
        self.changeUser('siteadmin')
        form = self._edit_form(cfg)
        widget = form.widgets['short_name']
        self.assertEqual(widget.mode, 'display')
        self._post_back_form(form)
        self.request.form['form.widgets.short_name'] = other_short_name
        self._save_edit_form(cfg)
        self.assertEqual(cfg.short_name, short_name)
        # the validator, for a form that edits the field
        field_validator = getMultiAdapter(
            (cfg, self.request, form, IMeetingConfig['short_name'], widget), IValidator)
        self.assertEqual(field_validator.method_name, 'validate_shortName')
        self.assertIsNone(field_validator.validate(short_name))
        self.assertIsNone(field_validator.validate(u'Other'))
        with self.assertRaises(Invalid) as cm:
            field_validator.validate(other_short_name)
        self.assertEqual(cm.exception.args[0], DUPLICATE_SHORT_NAME % other_short_name)

    def test_pm_EditFormValidatesPollTypeAndVoteValues(self):
        """The edit form checks 'default_poll_type' with the used poll types of
           the form, and the vote values of a linked vote with the used vote
           values of the form, also when these fields did not change."""
        cfg = self.meetingConfig
        self.changeUser('siteadmin')
        cfg.first_linked_vote_used_vote_values = ['no', 'abstain']
        cfg.next_linked_votes_used_vote_values = ['yes']
        self._post_back_edit_form(cfg)
        self.assertEqual(self._edit_form_errors(cfg), {})
        # remove the default poll type from the used poll types
        self.request.form['form.widgets.used_poll_types'] = [
            poll_type for poll_type in cfg.used_poll_types if poll_type != cfg.default_poll_type]
        self.assertEqual(
            self._edit_form_errors(cfg),
            {'default_poll_type': [translate(
                'error_default_poll_type_must_be_among_used_poll_types',
                domain='PloneMeeting', context=self.request)]})
        # select another default poll type
        self.request.form['form.widgets.default_poll_type'] = [
            poll_type for poll_type in cfg.used_poll_types if poll_type != cfg.default_poll_type][0]
        self.assertEqual(self._edit_form_errors(cfg), {})
        # remove a vote value that the linked votes use
        self._post_back_edit_form(cfg)
        self.request.form['form.widgets.used_vote_values'] = ['no', 'abstain']
        self.assertEqual(
            self._edit_form_errors(cfg),
            {'next_linked_votes_used_vote_values': [translate(
                'error_next_linked_votes_used_vote_values_must_be_among_used_vote_values',
                domain='PloneMeeting', context=self.request)]})
        self.request.form['form.widgets.used_vote_values'] = ['yes', 'no']
        self.assertEqual(
            self._edit_form_errors(cfg),
            {'first_linked_vote_used_vote_values': [translate(
                'error_first_linked_vote_used_vote_values_must_be_among_used_vote_values',
                domain='PloneMeeting', context=self.request)]})

    def test_pm_EditFormValidatesItemAdviceEditStates(self):
        """The edit form checks 'item_advice_edit_states' with the item advice
           states of the form, also when the field did not change."""
        cfg = self.meetingConfig
        self.changeUser('siteadmin')
        cfg.item_advice_states = ['proposed']
        cfg.item_advice_edit_states = ['proposed', 'validated']
        self._post_back_edit_form(cfg)
        self.assertEqual(self._edit_form_errors(cfg), {})
        # an advice can be given in a state in which it can not be edited
        self.request.form['form.widgets.item_advice_states'] = ['itemcreated', 'proposed']
        errors = self._edit_form_errors(cfg)
        self.assertEqual(list(errors), ['item_advice_edit_states'])
        self.assertEqual(
            errors['item_advice_edit_states'],
            [translate('itemAdviceEditStates_validation_error',
                       domain='PloneMeeting',
                       mapping={'missingStates': translate_list(['itemcreated'])},
                       context=self.request)])
        self.request.form['form.widgets.item_advice_edit_states'] = ['itemcreated', 'proposed', 'validated']
        self.assertEqual(self._edit_form_errors(cfg), {})

    def test_pm_EditFormValidatesInsertingMethodsOnAddItem(self):
        """The edit form checks 'inserting_methods_on_add_item' with the used
           item attributes of the form, also when the field did not change."""
        cfg = self.meetingConfig
        self._enableField('category')
        self.changeUser('siteadmin')
        cfg.inserting_methods_on_add_item = [{'inserting_method': 'on_categories', 'reverse': '0'}]
        self._post_back_edit_form(cfg)
        self.assertEqual(self._edit_form_errors(cfg), {})
        # the config does not use the categories any more
        self.request.form['form.widgets.used_item_attributes'] = [
            attr for attr in cfg.used_item_attributes if attr != 'category']
        self.assertEqual(
            self._edit_form_errors(cfg),
            {'inserting_methods_on_add_item': [translate(
                'inserting_methods_not_using_categories_error',
                domain='PloneMeeting', context=self.request)]})
        # select another inserting method
        self._post_grid_cell(cfg, 'inserting_methods_on_add_item', 'inserting_method',
                             ['on_proposing_groups'], inserting_method='on_categories')
        self.assertEqual(self._edit_form_errors(cfg), {})

    def test_pm_EditFormValidatesDataGrids(self):
        """The edit form shows on the field the errors of validate_listTypes,
           validate_labelsConfig, validate_meetingConfigsToCloneTo,
           validate_onMeetingTransitionItemActionToExecute and of the
           certified signatures validator."""
        cfg = self.meetingConfig
        self.changeUser('siteadmin')

        def _msg(msgid):
            return [translate(msgid, domain='PloneMeeting', context=self.request)]

        # list_types: the identifier of a new row has a wrong format
        self._post_back_edit_form(cfg)
        self.assertEqual(self._edit_form_errors(cfg), {})
        self._add_grid_row('list_types', identifier=u'Wrong1', label=u'Wrong',
                           used_in_inserting_method=['1'])
        self.assertEqual(self._edit_form_errors(cfg),
                         {'list_types': _msg('error_list_types_wrong_identifier_format')})
        self.request.form['form.widgets.list_types.{0}.widgets.identifier'.format(
            len(cfg.list_types))] = u'other'
        self.assertEqual(self._edit_form_errors(cfg), {})
        # labels_config: the first row is not the default configuration
        self._post_back_edit_form(cfg)
        self._post_grid_cell(cfg, 'labels_config', 'label_id', ['--NOVALUE--'], label_id='*')
        self.assertEqual(self._edit_form_errors(cfg),
                         {'labels_config': _msg('labels_config_first_row_must_be_default_config')})
        # meeting_configs_to_clone_to: two rows for the same config, a row without transition
        self._post_back_edit_form(cfg)
        other_cfg_id = cfg.meeting_configs_to_clone_to[0]['meeting_config']
        self._add_grid_row('meeting_configs_to_clone_to', meeting_config=[other_cfg_id],
                           trigger_workflow_transitions_until=[NO_TRIGGER_WF_TRANSITION_UNTIL])
        self.assertEqual(self._edit_form_errors(cfg),
                         {'meeting_configs_to_clone_to': _msg('can_not_define_two_rows_for_same_meeting_config')})
        self._post_back_edit_form(cfg)
        self._post_grid_cell(cfg, 'meeting_configs_to_clone_to', 'trigger_workflow_transitions_until',
                             ['--NOVALUE--'], meeting_config=other_cfg_id)
        self.assertEqual(self._edit_form_errors(cfg),
                         {'meeting_configs_to_clone_to': _msg('transition_not_from_selected_meeting_config')})
        # on_meeting_transition_item_action_to_execute: an expression action without expression
        self._post_back_edit_form(cfg)
        meeting_transition = cfg.on_meeting_transition_item_action_to_execute[0]['meeting_transition']
        self._add_grid_row('on_meeting_transition_item_action_to_execute',
                           meeting_transition=[meeting_transition],
                           item_action=[EXECUTE_EXPR_VALUE],
                           tal_expression=u'')
        self.assertEqual(
            self._edit_form_errors(cfg),
            {'on_meeting_transition_item_action_to_execute': _msg('on_meeting_transition_item_action_tal_expr_error')})
        self.request.form['form.widgets.on_meeting_transition_item_action_to_execute.{0}.widgets.tal_expression'.format(
            len(cfg.on_meeting_transition_item_action_to_execute))] = u'python: True'
        self.assertEqual(self._edit_form_errors(cfg), {})
        # certified_signatures: the signatures are not ordered by number
        self._post_back_edit_form(cfg)
        self._add_grid_row('certified_signatures', signature_number=['2'], name=u'Name 2', function=u'Function 2')
        self._add_grid_row('certified_signatures', signature_number=['1'], name=u'Name 1', function=u'Function 1')
        self.assertEqual(self._edit_form_errors(cfg),
                         {'certified_signatures': _msg('error_certified_signatures_order')})
        self.request.form['form.widgets.certified_signatures.{0}.widgets.signature_number'.format(
            len(cfg.certified_signatures) + 1)] = ['3']
        self.assertEqual(self._edit_form_errors(cfg), {})

    def test_pm_EditFormValidatesAttributesAndEvents(self):
        """The edit form shows on the field the errors of validate_usedItemAttributes,
           validate_usedMeetingAttributes and validate_mailItemEvents."""
        cfg = self.meetingConfig
        self.changeUser('siteadmin')

        def _msg(msgid, **mapping):
            return [translate(msgid, domain='PloneMeeting', mapping=mapping, context=self.request)]

        self._post_back_edit_form(cfg)
        self.assertEqual(self._edit_form_errors(cfg), {})
        self.request.form['form.widgets.used_item_attributes'] = \
            list(cfg.used_item_attributes) + ['proposing_group_with_group_in_charge', 'groups_in_charge']
        self.assertEqual(
            self._edit_form_errors(cfg),
            {'used_item_attributes': _msg('no_proposingGroupWithGroupInCharge_and_groupsInCharge')})
        self.request.form['form.widgets.used_item_attributes'] = \
            list(cfg.used_item_attributes) + ['groups_in_charge']
        self.assertEqual(self._edit_form_errors(cfg), {})
        self.request.form['form.widgets.used_meeting_attributes'] = ['signatures', 'signatories']
        self.assertEqual(self._edit_form_errors(cfg),
                         {'used_meeting_attributes': _msg('no_signatories_and_signatures')})
        self.request.form['form.widgets.used_meeting_attributes'] = ['signatures']
        self.assertEqual(self._edit_form_errors(cfg), {})
        self.request.form['form.widgets.mail_item_events'] = ['adviceToGive', 'adviceToGiveByUser']
        vocab = get_vocab(cfg, 'plonemeeting.core.vocabularies.item_events_vocabulary')
        self.assertEqual(
            self._edit_form_errors(cfg),
            {'mail_item_events': _msg(
                'mail_item_events_conflicts',
                conflicting_notifications=u", ".join(
                    [vocab.getTerm('adviceToGive').title, vocab.getTerm('adviceToGiveByUser').title]))})
        self.request.form['form.widgets.mail_item_events'] = ['adviceToGive']
        self.assertEqual(self._edit_form_errors(cfg), {})

    def test_pm_EditFormValidatesWorkflowInterfaces(self):
        """The edit form shows on the field the errors of the validators of
           the four workflow interfaces."""
        cfg = self.meetingConfig
        self.changeUser('siteadmin')
        self._post_back_edit_form(cfg)
        self.assertEqual(self._edit_form_errors(cfg), {})
        # every stored value is a correct value
        for name in ('itemConditionsInterface', 'itemActionsInterface',
                     'meetingConditionsInterface', 'meetingActionsInterface'):
            self.assertIsNone(getattr(cfg, 'validate_' + name)(getattr(cfg, _at_to_dx(name))))
        # an interface that does not exist
        for name in ('item_conditions_interface', 'item_actions_interface',
                     'meeting_conditions_interface', 'meeting_actions_interface'):
            self._post_back_edit_form(cfg)
            self.request.form['form.widgets.' + name] = u'plonemeeting.core.interfaces.IUnknown'
            errors = self._edit_form_errors(cfg)
            self.assertEqual(list(errors), [name])
            self.assertIn('IUnknown', errors[name][0])
        # the interface of the item conditions is not an interface of meeting conditions
        self._post_back_edit_form(cfg)
        self.request.form['form.widgets.meeting_conditions_interface'] = cfg.item_conditions_interface
        errors = self._edit_form_errors(cfg)
        self.assertEqual(list(errors), ['meeting_conditions_interface'])
        self.assertIn('IMeetingWorkflowConditions', errors['meeting_conditions_interface'][0])

    def test_pm_UsingGroupsNewConfig(self):
        """A new config that uses 'using_groups' uses the MEETING_REMOVE_MOG_WFA WFA."""
        self.changeUser('siteadmin')
        self.assertTrue('MeetingObserverGlobal' in self.meetingConfig.getMeetingWorkflow(
            True).states['created'].permission_roles[View])
        new_cfg = self.create('MeetingConfig', using_groups=[self.vendors_uid])
        self.assertEqual(new_cfg.using_groups, [self.vendors_uid])
        self.assertTrue(MEETING_REMOVE_MOG_WFA in new_cfg.wf_adaptations)
        meeting_wf = new_cfg.getMeetingWorkflow(True)
        self.assertFalse('MeetingObserverGlobal' in
                         meeting_wf.states['created'].permission_roles[View])

    def test_pm_SearchesTALCondition(self):
        """Every 'tal_condition' of MeetingConfig._searchesInfo is a valid
           python expression, and the 'tal_condition' of every DashboardCollection
           of the MeetingConfig may be evaluated without error."""
        cfg = self.meetingConfig
        # syntax of every tal_condition, including searches not created in the config
        for search_id, search_info in cfg._searchesInfo().items():
            tal_condition = search_info.get('tal_condition', '').strip()
            if not tal_condition:
                continue
            self.assertTrue(tal_condition.startswith('python:'), search_id)
            try:
                compile(tal_condition[len('python:'):].strip(), search_id, 'eval')
            except SyntaxError as exc:
                self.fail('Wrong tal_condition for search "{0}": {1}'.format(search_id, exc))
        # evaluate every tal_condition as a user who is not Manager,
        # so the tal_condition is not bypassed
        self.changeUser('pmManager')
        for collection in cfg.searches.objectValues():
            for search in [collection] + list(getattr(collection, 'objectValues', lambda: [])()):
                if search.portal_type != 'DashboardCollection':
                    continue
                adapted = ITALCondition(search)
                extra_expr_ctx = adapted.complete_extra_expr_ctx({'fromPortletTodo': False})
                try:
                    evaluateExpressionFor(adapted, extra_expr_ctx=extra_expr_ctx, raise_on_error=True)
                except Exception as exc:
                    self.fail('Error evaluating tal_condition of search "{0}": {1}'.format(
                        search.getId(), exc))

    def test_pm_GetTransitionsForPresentingAnItemNoMeeting(self):
        """When the config does not use meetings, there is no 'present' transition."""
        if not self._check_wfa_available(['no_meeting']):
            return
        cfg = self.meetingConfig
        cfg2 = self.meetingConfig2
        cfg_id = cfg.getId()
        self._activate_wfas(())
        transitions = cfg.getTransitionsForPresentingAnItem()
        self.assertEqual(transitions[-1], 'present')
        until_presented = cfg2.listTransitionsUntilPresented().keys()
        self.assertTrue('{0}.present'.format(cfg_id) in until_presented)
        # not using meetings
        self._activate_wfas(('no_meeting', ))
        self.assertEqual(cfg.getTransitionsForPresentingAnItem(), transitions[:-1])
        self.assertFalse('present' in cfg.getTransitionsForPresentingAnItem())
        until_presented = cfg2.listTransitionsUntilPresented().keys()
        self.assertFalse('{0}.present'.format(cfg_id) in until_presented)
        for tr in transitions[:-1]:
            self.assertTrue('{0}.{1}'.format(cfg_id, tr) in until_presented)

    def test_pm_UsingGroupsNoMeeting(self):
        """When the 'no_meeting' WFA is used, the MEETING_REMOVE_MOG_WFA WFA
           is not enabled when MeetingConfig.using_groups is defined.
           It is enabled again when 'no_meeting' is disabled."""
        if not self._check_wfa_available(['no_meeting']):
            return
        cfg = self.meetingConfig
        self._activate_wfas(())
        # enabling using_groups enables MEETING_REMOVE_MOG_WFA
        self.changeUser('siteadmin')
        cfg.setUsingGroups((self.vendors_uid, ))
        notify(ObjectModifiedEvent(cfg))
        self.assertTrue(MEETING_REMOVE_MOG_WFA in cfg.wf_adaptations)
        # enabling 'no_meeting' disables MEETING_REMOVE_MOG_WFA
        cfg.wf_adaptations = list(cfg.wf_adaptations) + ['no_meeting']
        notify(ObjectModifiedEvent(cfg))
        self.assertEqual(cfg.wf_adaptations, ['no_meeting'])
        # disabling 'no_meeting' enables MEETING_REMOVE_MOG_WFA again
        self.assertFalse(cfg.validate_workflowAdaptations([]))
        cfg.wf_adaptations = []
        notify(ObjectModifiedEvent(cfg))
        self.assertEqual(cfg.wf_adaptations, [MEETING_REMOVE_MOG_WFA])
        # enabling 'no_meeting' and disabling using_groups at the same time
        cfg.wf_adaptations = ['no_meeting']
        cfg.setUsingGroups([])
        notify(ObjectModifiedEvent(cfg))
        self.assertEqual(cfg.wf_adaptations, ['no_meeting'])
        cfg.setUsingGroups((self.vendors_uid, ))
        cfg.wf_adaptations = []
        notify(ObjectModifiedEvent(cfg))
        self.assertEqual(cfg.wf_adaptations, [MEETING_REMOVE_MOG_WFA])
        cfg.setUsingGroups([])
        cfg.wf_adaptations = ['no_meeting']
        cfg.setUsingGroups((self.vendors_uid, ))
        notify(ObjectModifiedEvent(cfg))
        self.assertEqual(cfg.wf_adaptations, ['no_meeting'])
        # disable then enable using_groups again
        cfg.setUsingGroups([''])
        notify(ObjectModifiedEvent(cfg))
        self.assertEqual(cfg.wf_adaptations, ['no_meeting'])
        cfg.setUsingGroups((self.vendors_uid, ))
        notify(ObjectModifiedEvent(cfg))
        self.assertEqual(cfg.wf_adaptations, ['no_meeting'])
        # disable using_groups
        cfg.setUsingGroups([''])
        notify(ObjectModifiedEvent(cfg))
        self.assertEqual(cfg.wf_adaptations, ['no_meeting'])

    def test_pm_UsingGroupsMailMeetingEvents(self):
        """When MeetingConfig.usingGroups is defined, mail notifications are not
           wrongly sent to wrong user."""
        cfg = self.meetingConfig
        cfg.mail_meeting_events = ['meeting_state_changed_freeze']
        # test without usingGroups then enable it
        self.changeUser('pmManager')
        meeting = self.create('Meeting')
        self.freezeMeeting(meeting)
        recipients, subject, body = sendMailIfRelevant(
            meeting,
            event='meeting_state_changed_freeze',
            value=View,
            isPermission=True,
            debug=True)
        dev_creator1_mail = u'M. PMCreator One <pmcreator1@plonemeeting.org>'
        dev_reviewer1_mail = u'M. PMReviewer One <pmreviewer1@plonemeeting.org>'
        ven_creator2_mail = u'M. PMCreator Two <pmcreator2@plonemeeting.org>'
        ven_reviewer2_mail = u'M. PMReviewer Two <pmreviewer2@plonemeeting.org>'
        # developers only access now
        self.assertTrue(dev_creator1_mail in recipients)
        self.assertTrue(dev_reviewer1_mail in recipients)
        # vendors, will have access after as well
        self.assertTrue(ven_creator2_mail in recipients)
        self.assertTrue(ven_reviewer2_mail in recipients)
        # enable usingGroups
        self.changeUser('siteadmin')
        cfg.setUsingGroups((self.vendors_uid, ))
        notify(ObjectModifiedEvent(cfg))
        # developers did not receive the email
        recipients, subject, body = sendMailIfRelevant(
            meeting,
            event='meeting_state_changed_freeze',
            value=View,
            isPermission=True,
            debug=True)
        self.assertFalse(dev_creator1_mail in recipients)
        self.assertFalse(dev_reviewer1_mail in recipients)
        self.assertTrue(ven_creator2_mail in recipients)
        self.assertTrue(ven_reviewer2_mail in recipients)

    def test_pm_Get_transitions_to_close_a_meeting(self):
        """Suite of transitions to close a meeting."""
        cfg = self.meetingConfig
        cfg2 = self.meetingConfig2
        # apply a default set of WFAs
        self._activate_wfas(['delayed'])
        self._activate_wfas(['delayed'], cfg=cfg2)
        self.assertEqual(cfg.get_transitions_to_close_a_meeting(),
                         ['freeze', 'publish', 'decide', 'close'])
        self.assertEqual(cfg2.get_transitions_to_close_a_meeting(),
                         ['freeze', 'publish', 'decide', 'close'])
        self._activate_wfas(['no_publication'])
        self.assertEqual(cfg.get_transitions_to_close_a_meeting(),
                         ['freeze', 'decide', 'close'])
        self._activate_wfas(['no_freeze'])
        self.assertEqual(cfg.get_transitions_to_close_a_meeting(),
                         ['publish', 'decide', 'close'])
        self._activate_wfas(['no_freeze', 'no_publication'])
        self.assertEqual(cfg.get_transitions_to_close_a_meeting(),
                         ['decide', 'close'])
        self._activate_wfas(['no_freeze', 'no_publication', 'no_decide'])
        self.assertEqual(cfg.get_transitions_to_close_a_meeting(), ['close'])


    def test_pm_VocabulariesNoValueContext(self):
        """DGF row rendering passes NO_VALUE as context; vocabulary factories must not crash."""
        from z3c.form.interfaces import NO_VALUE
        from plonemeeting.core.vocabularies import AdviceWorkflowAdaptationsVocabularyFactory
        from plonemeeting.core.vocabularies import ItemFieldsConfigVocabularyFactory
        from plonemeeting.core.vocabularies import WorkflowAdaptationsVocabularyFactory
        cfg = self.meetingConfig
        self.request['PUBLISHED'] = cfg
        for factory in (ItemFieldsConfigVocabularyFactory,
                        WorkflowAdaptationsVocabularyFactory,
                        AdviceWorkflowAdaptationsVocabularyFactory):
            voc = factory(NO_VALUE)
            self.assertTrue(hasattr(voc, 'by_token'))

    def test_pm_ItemFieldsConfigVocabulary(self):
        """MeetingConfig.item_fields_config lists the Dexterity names of the
           configurable item fields. The default config validates."""
        from plonemeeting.core.content.meetingconfig import IMeetingConfig
        from zope.schema.interfaces import ValidationError
        cfg = self.meetingConfig
        self.request['PUBLISHED'] = cfg
        vocab = get_vocab(
            cfg, 'plonemeeting.core.vocabularies.item_fields_config_vocabulary')
        self.assertEqual(
            sorted(vocab.by_token),
            ['groups_in_charge_notes', 'needed_follow_up', 'provided_follow_up'])
        self.assertEqual(
            sorted(row['name'] for row in cfg.item_fields_config),
            ['groups_in_charge_notes', 'needed_follow_up', 'provided_follow_up'])
        field = IMeetingConfig['item_fields_config'].bind(cfg)
        field.validate(list(cfg.item_fields_config))
        # an Archetypes field name is refused
        wrong_config = deepcopy(list(cfg.item_fields_config))
        wrong_config[0]['name'] = 'neededFollowUp'
        self.assertRaises(ValidationError, field.validate, wrong_config)

    def test_pm_ContentAnnexTypesVocabulary(self):
        """The ContentCategory.after_scan_change_annex_type_to vocabulary
           depends on the kind of annex type: item, meeting or advice."""
        cfg = self.meetingConfig
        item_annex_type = cfg.annexes_types.item_annexes.get('item-annex')
        item_annex_type_uid = item_annex_type.UID()
        item_decision_annex_type = cfg.annexes_types.item_decision_annexes.get('decision-annex')
        item_decision_annex_type_uid = item_decision_annex_type.UID()
        meeting_annex_type = cfg.annexes_types.meeting_annexes.get('meeting-annex')
        meeting_annex_type_uid = meeting_annex_type.UID()
        advice_annex_type = cfg.annexes_types.advice_annexes.get('advice-annex')
        advice_annex_type_uid = advice_annex_type.UID()
        vocab_name = "plonemeeting.core.vocabularies.content_annex_types_vocabulary"
        # an item annex type goes to an item or an item decision annex type
        item_annex_type_values = get_vocab_values(item_annex_type, vocab_name)
        self.assertTrue(item_annex_type_uid in item_annex_type_values)
        self.assertTrue(item_decision_annex_type_uid in item_annex_type_values)
        self.assertFalse(meeting_annex_type_uid in item_annex_type_values)
        self.assertFalse(advice_annex_type_uid in item_annex_type_values)
        # item decision annex type
        item_decision_annex_type_values = get_vocab_values(item_decision_annex_type, vocab_name)
        self.assertTrue(item_annex_type_uid in item_decision_annex_type_values)
        self.assertTrue(item_decision_annex_type_uid in item_decision_annex_type_values)
        self.assertFalse(meeting_annex_type_uid in item_decision_annex_type_values)
        self.assertFalse(advice_annex_type_uid in item_decision_annex_type_values)
        # meeting annex type
        meeting_annex_type_values = get_vocab_values(meeting_annex_type, vocab_name)
        self.assertFalse(item_annex_type_uid in meeting_annex_type_values)
        self.assertFalse(item_decision_annex_type_uid in meeting_annex_type_values)
        self.assertTrue(meeting_annex_type_uid in meeting_annex_type_values)
        self.assertFalse(advice_annex_type_uid in meeting_annex_type_values)
        # advice annex type
        advice_annex_type_values = get_vocab_values(advice_annex_type, vocab_name)
        self.assertFalse(item_annex_type_uid in advice_annex_type_values)
        self.assertFalse(item_decision_annex_type_uid in advice_annex_type_values)
        self.assertFalse(meeting_annex_type_uid in advice_annex_type_values)
        self.assertTrue(advice_annex_type_uid in advice_annex_type_values)
        # the add form gives the annex group as context
        self.assertEqual(
            get_vocab_values(cfg.annexes_types.meeting_annexes, vocab_name),
            meeting_annex_type_values)

    def test_pm_UpdateFolderTitle(self):
        """When MeetingConfig.folder_title changes, the title of every member
           meeting folder of this config changes too."""
        cfg = self.meetingConfig
        cfg_id = cfg.getId()
        # create every member config folder
        for member_folder_id in self.portal.Members.objectIds():
            self.changeUser(member_folder_id)
            self.tool.getPloneMeetingFolder(cfg_id)
        self.assertTrue(cfg._get_all_meeting_folders())
        for member_folder in self.portal.Members.objectValues():
            self.assertEqual(member_folder.mymeetings.get(cfg_id).Title(), cfg.folder_title)
        old_title = cfg.folder_title
        # a change of another field does not update the folders
        cfg.folder_title = u'Another title h\xe9h\xe9'
        notify(ObjectModifiedEvent(cfg, Attributes(IMeetingConfig, 'short_name')))
        for member_folder in self.portal.Members.objectValues():
            self.assertEqual(member_folder.mymeetings.get(cfg_id).Title(), old_title)
        # a change of folder_title updates every member meeting folder
        notify(ObjectModifiedEvent(cfg, Attributes(IMeetingConfig, 'folder_title')))
        for member_folder in self.portal.Members.objectValues():
            folder = member_folder.mymeetings.get(cfg_id)
            self.assertEqual(folder.Title(), u'Another title h\xe9h\xe9')
            self.assertEqual(
                uuidToCatalogBrain(folder.UID(), unrestricted=True).Title,
                u'Another title h\xe9h\xe9')
        # an event without descriptions also updates the folders
        cfg.folder_title = old_title
        notify(ObjectModifiedEvent(cfg))
        for member_folder in self.portal.Members.objectValues():
            self.assertEqual(member_folder.mymeetings.get(cfg_id).Title(), old_title)


def test_suite():
    from plonemeeting.core.tests.PloneMeetingTestCase import makeSuite
    from unittest import TestSuite
    suite = TestSuite()
    suite.addTest(makeSuite(testMeetingConfig, prefix='test_pm_'))
    return suite
