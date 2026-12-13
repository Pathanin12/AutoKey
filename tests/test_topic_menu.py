import unittest

from constants.routes import PAGE_BT40, PAGE_CONFIG, PAGE_INCOME, PAGE_KA_SOB, PAGE_KA_TAM, PAGE_PND1, PAGE_PND2, PAGE_PND3, PAGE_PND30, PAGE_PP30, PAGE_SSO, PAGE_WCF, PAGE_PAYROLL, UI_TEXT
from constants.topic_menu import (
    TOPIC_BT40_ID,
    TOPIC_INCOME_ID,
    TOPIC_KA_SOB_ID,
    TOPIC_KA_TAM_ID,
    TOPIC_MENU_ITEMS,
    TOPIC_PND1_ID,
    TOPIC_PND2_ID,
    TOPIC_PND3_ID,
    TOPIC_PND30_ID,
    TOPIC_PAYROLL_ID,
    TOPIC_PP30_ID,
    TOPIC_SSO_ID,
    TOPIC_WCF_ID,
)


class TopicMenuTests(unittest.TestCase):
    def test_first_menu_has_twelve_topics(self) -> None:
        ids = [item.id for item in TOPIC_MENU_ITEMS]
        self.assertEqual(
            ids,
            [
                TOPIC_KA_TAM_ID,
                TOPIC_KA_SOB_ID,
                TOPIC_PP30_ID,
                TOPIC_PND30_ID,
                TOPIC_PND1_ID,
                TOPIC_PND2_ID,
                TOPIC_PND3_ID,
                TOPIC_BT40_ID,
                TOPIC_INCOME_ID,
                TOPIC_SSO_ID,
                TOPIC_WCF_ID,
                TOPIC_PAYROLL_ID,
            ],
        )
        self.assertEqual(TOPIC_MENU_ITEMS[0].title, UI_TEXT["menu_ka_tam"])
        self.assertEqual(TOPIC_MENU_ITEMS[0].page_route, PAGE_KA_TAM)
        self.assertEqual(TOPIC_MENU_ITEMS[1].title, UI_TEXT["menu_ka_sob"])
        self.assertEqual(TOPIC_MENU_ITEMS[1].page_route, PAGE_KA_SOB)
        self.assertEqual(TOPIC_MENU_ITEMS[2].title, UI_TEXT["menu_pp30"])
        self.assertEqual(TOPIC_MENU_ITEMS[2].page_route, PAGE_PP30)
        self.assertEqual(TOPIC_MENU_ITEMS[3].title, UI_TEXT["menu_pnd30"])
        self.assertEqual(TOPIC_MENU_ITEMS[3].page_route, PAGE_PND30)
        self.assertEqual(TOPIC_MENU_ITEMS[4].title, UI_TEXT["menu_pnd1"])
        self.assertEqual(TOPIC_MENU_ITEMS[4].page_route, PAGE_PND1)
        self.assertEqual(TOPIC_MENU_ITEMS[5].title, UI_TEXT["menu_pnd2"])
        self.assertEqual(TOPIC_MENU_ITEMS[5].page_route, PAGE_PND2)
        self.assertEqual(TOPIC_MENU_ITEMS[6].title, UI_TEXT["menu_pnd3"])
        self.assertEqual(TOPIC_MENU_ITEMS[6].page_route, PAGE_PND3)
        self.assertEqual(TOPIC_MENU_ITEMS[7].title, UI_TEXT["menu_bt40"])
        self.assertEqual(TOPIC_MENU_ITEMS[7].page_route, PAGE_BT40)
        self.assertEqual(TOPIC_MENU_ITEMS[8].title, UI_TEXT["menu_income"])
        self.assertEqual(TOPIC_MENU_ITEMS[8].page_route, PAGE_INCOME)
        self.assertEqual(TOPIC_MENU_ITEMS[9].title, UI_TEXT["menu_sso"])
        self.assertEqual(TOPIC_MENU_ITEMS[9].page_route, PAGE_SSO)
        self.assertEqual(TOPIC_MENU_ITEMS[10].title, UI_TEXT["menu_wcf"])
        self.assertEqual(TOPIC_MENU_ITEMS[10].page_route, PAGE_WCF)
        self.assertEqual(TOPIC_MENU_ITEMS[11].title, UI_TEXT["menu_payroll"])
        self.assertEqual(TOPIC_MENU_ITEMS[11].page_route, PAGE_PAYROLL)

    def test_config_route_is_separate_from_topics(self) -> None:
        self.assertEqual(UI_TEXT["menu_config"], "Config")
        self.assertEqual(PAGE_CONFIG, "config")
        self.assertNotIn(PAGE_CONFIG, [item.page_route for item in TOPIC_MENU_ITEMS])


if __name__ == "__main__":
    unittest.main()
