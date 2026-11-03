# -*- coding: utf-8 -*-
# flake8: noqa

from __future__ import absolute_import, print_function

from collections import OrderedDict
from datetime import datetime
from DateTime import DateTime
from imio.helpers.cache import get_current_user_id
from imio.helpers.cache import get_plone_groups_for_user
from imio.helpers.cache import invalidate_cachekey_volatile_for
from imio.helpers.content import add_to_annotation
from imio.helpers.content import del_from_annotation
from imio.helpers.content import get_from_annotation
from imio.helpers.content import get_user_fullname
from imio.helpers.content import object_values
from imio.helpers.content import pop_from_annotation
from imio.helpers.content import set_to_annotation
from imio.helpers.date import formatDate
from imio.helpers.date import wordizeDate
from imio.helpers.workflow import get_state_infos
from imio.helpers.workflow import update_role_mappings_for
from imio.helpers.xhtml import removeCssClasses
from imio.helpers.xhtml import unescape_html
from imio.history.utils import getLastWFAction
from Products.CPUtils.Extensions.utils import fileSize
from Products.CPUtils.Extensions.utils import tobytes
from plonemeeting.core.browser.meeting import get_default_attendees
from plonemeeting.core.browser.meeting import get_default_signatories
from plonemeeting.core.browser.meeting import get_default_voters
from plonemeeting.core.browser.views import is_all_count
from plonemeeting.core.browser.views import print_votes
from plonemeeting.core.ftw_labels.utils import get_labels
from plonemeeting.core.utils import anonymize_raw_text
from plonemeeting.core.utils import cleanMemoize
from plonemeeting.core.utils import cropHTML
from plonemeeting.core.utils import display_as_html
from plonemeeting.core.utils import down_or_up_wf
from plonemeeting.core.utils import escape
from plonemeeting.core.utils import field_is_empty
from plonemeeting.core.utils import fieldIsEmpty
from plonemeeting.core.utils import get_annexes
from plonemeeting.core.utils import get_attendee_short_title
from plonemeeting.core.utils import get_gn_position_name
from plonemeeting.core.utils import get_internal_number
from plonemeeting.core.utils import get_next_meeting
from plonemeeting.core.utils import get_prefixed_gn_position_name
from plonemeeting.core.utils import get_public_url
from plonemeeting.core.utils import get_referer_obj
from plonemeeting.core.utils import getAdvicePortalTypeIds
from plonemeeting.core.utils import getCurrentMeetingObject
from plonemeeting.core.utils import is_proposing_group_editor
from plonemeeting.core.utils import is_transition_before_date
from plonemeeting.core.utils import isPowerObserverForCfg
from plonemeeting.core.utils import listifySignatures
from plonemeeting.core.utils import normalize
from plonemeeting.core.utils import normalize_id
from plonemeeting.core.utils import number_word
from plonemeeting.core.utils import org_id_to_uid
from plonemeeting.core.utils import reindex_object
from plonemeeting.core.utils import set_dx_value
from plonemeeting.core.utils import set_internal_number
from plonemeeting.core.utils import toHTMLStrikedContent
from plonemeeting.core.utils import uncapitalize
# a TAL condition can call utils.set(...)
from builtins import set
