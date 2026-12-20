from django.test import SimpleTestCase

from at_ontology_structure.apps.course_structure.enums import CourseElementType
from at_ontology_structure.apps.course_structure.enums import hierarchy_warning


class HierarchyWarningTest(SimpleTestCase):
    def test_expected_transitions_have_no_warning(self):
        assert hierarchy_warning(None, CourseElementType.SECTION) is None
        assert hierarchy_warning(CourseElementType.SECTION, CourseElementType.SUBSECTION) is None
        assert hierarchy_warning(CourseElementType.SUBSECTION, CourseElementType.TOPIC) is None
        assert hierarchy_warning(CourseElementType.TOPIC, CourseElementType.SUBTOPIC) is None
        assert hierarchy_warning(CourseElementType.SUBTOPIC, CourseElementType.SUBTOPIC) is None

    def test_nonrecommended_transitions_warn(self):
        assert hierarchy_warning(None, CourseElementType.TOPIC) is not None
        assert hierarchy_warning(CourseElementType.SECTION, CourseElementType.TOPIC) is not None
        assert hierarchy_warning(CourseElementType.TOPIC, CourseElementType.SECTION) is not None
