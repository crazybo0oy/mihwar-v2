"""2.1.0: data of the owner's SRS template (no imports: also used by reference_catalog). See srs_template.py."""

CHAPTERS = {1: ("المقدمة", "Introduction"), 2: ("الوصف العام", "Overall Description"),
            3: ("مواصفات المتطلبات", "Requirements Specification")}

FIXED_EN = {
    "deliverables": (
        "The deliverable will include a training simulation of the scenario described in this document, along with "
        "a report assessing the accuracy of the trainee's performance."),
    "doc_overview": (
        "The second part of the document outlines the functionalities of the simulation. It presents informal "
        "requirements to provide context for the technical specifications in the Requirement Specification chapter. "
        "The Requirement Specification chapter, written for software developers, details the training "
        "functionalities in technical terms. Both sections describe the same product but are tailored for "
        "different audiences."),
    "glossary": (
        "VR (Virtual Reality): a computer-simulated environment the user interacts with.\n"
        "HMD: head-mounted display (VR headset).\n"
        "NPC (Non-player Character): a character in the simulation that the participant does not control.\n"
        "Trainee: the participant who performs the scenario.\n"
        "Admin: the person who operates the scenario and trains others on it."),
    "users_methodology": (
        "Participants: targeted users are trainees who need to learn the procedures described in this document.\n"
        "Admins: must have a basic understanding of how the scenario works and must be able to train others on "
        "using the scenario properly.\n\n"
        "Development methodology: the development methodology that will be used in this project is Scrum. Scrum is "
        "an agile, incremental and iterative methodology. The work is divided into sprints of equal length (30 days "
        "on average); every sprint includes tasks with their own story points and risk points, and the development "
        "team holds a daily meeting of at most 15 minutes. Scrum has three roles: the product owner delivers the "
        "requirements, the scrum master manages the development team, and the development team builds the project "
        "according to schedule. Short sprints and constant feedback make it easy to cope with changes and to handle "
        "problems swiftly, delivering a quality product within the scheduled timeframe."),
    "functional": "- Loading Level\n- Main UI\n- Game Level\n- Report Page",
    "nonfunctional_safety": (
        "Performance: the training simulation should run smoothly on the specified device, fulfilling the "
        "performance requirements in section 3.1.\n"
        "Portability: the project requires the setup of a PC and a headset; training can take place in other "
        "locations by setting up the equipment there.\n"
        "Scalability: after delivery, new features can be developed upon the submission of a new project "
        "application form.\n"
        "Usability: designed for ease of use by individuals with minimal VR experience.\n"
        "Security: since no data is acquired and saved, there are no security requirements.\n"
        "Safety: this project is deployed on VR; maintain a spacious, obstacle-free area while the trainee wears "
        "the headset, and stop immediately in case of nausea or discomfort."),
}

# (code, name_ar, name_en, chapter, source); source: card | fixed | user (shown in the editor)
SECTIONS: list[tuple[str, str, str, int, str]] = [
    ("purpose", "الغرض والمستفيدون", "Purpose", 1, "user"),
    ("learning_objectives", "الأهداف التعليمية", "Learning Objectives", 1, "user"),
    ("scope", "النطاق", "Scope of Project", 1, "user"),
    ("stakeholders", "أصحاب المصلحة", "Stakeholders", 1, "card"),
    ("deliverables", "المخرجات", "Deliverables", 1, "fixed"),
    ("references", "المراجع", "References", 1, "user"),
    ("glossary", "المصطلحات", "Glossary", 1, "fixed"),
    ("doc_overview", "نظرة عامة على الوثيقة", "Overview of the Document", 1, "fixed"),
    ("scenario_description", "وصف السيناريو", "Product Perspective", 2, "user"),
    ("scenario_steps", "خطوات السيناريو", "Steps that must be done in the scenario", 2, "user"),
    ("operation_modes", "أوضاع التشغيل", "Operation Modes", 2, "user"),
    ("users_methodology", "خصائص المستخدمين ومنهجية التطوير", "User Characteristics and Development Methodology", 2, "fixed"),
    ("interfaces_performance", "الواجهات ومتطلبات الأداء", "External Interfaces and Performance Requirements", 3, "card"),
    ("functional", "المتطلبات الوظيفية", "Functional Requirements", 3, "fixed"),
    ("assessment", "التقييم والتقرير", "Assessment and Reporting", 3, "user"),
    ("nonfunctional_safety", "المتطلبات غير الوظيفية والسلامة", "Nonfunctional and Safety Requirements", 3, "fixed"),
    ("constraints", "القيود والاعتماديات", "Constraints and Dependencies", 3, "user"),
    ("acceptance", "معايير القبول", "Acceptance Criteria", 3, "user"),
    ("requirements_ar", "متطلبات السيناريو بالعربية", "Requirements in Arabic", 3, "user"),
]

# 2.0.0 default codes (older documents keep them): chapter used by the export
LEGACY_CHAPTER = {"introduction": 1, "scope": 1, "definitions": 1, "stakeholders": 1, "objectives": 1,
                  "scenario_flow": 2, "functional": 3, "non_functional": 3, "assessment": 3, "technical": 3,
                  "constraints": 3, "acceptance": 3}
LEGACY_CODES = tuple(LEGACY_CHAPTER)
CHAPTER = {**LEGACY_CHAPTER, **{c: ch for c, _, _, ch, _ in SECTIONS}}
SOURCE = {c: src for c, _, _, _, src in SECTIONS}
ARABIC_SECTIONS = {"requirements_ar"}  # always written right-to-left, Arabic title, even in an English document


def chapter_of(code: str) -> int:
    return CHAPTER.get(code, 3)
