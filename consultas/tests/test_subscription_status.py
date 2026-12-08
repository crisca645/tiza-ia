from datetime import timedelta

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.test import TestCase, override_settings
from django.utils import timezone

from consultas.models import ExternalIdentity, PaymentAttempt, Plan, Subscription
from consultas.services import suscripciones
from consultas.services.payu import _crear_suscripcion
from consultas.tests.crypto_test_settings import CryptoTestSettingsMixin


@override_settings(
    SECRET_KEY="django-suscripciones-sintetico",
    DEBUG=True,
    ALLOWED_HOSTS=["testserver"],
    AUTH0_DOMAIN="auth0-suscripciones.test",
    AUTH0_CLIENT_ID="auth0-suscripciones-id",
    AUTH0_CLIENT_SECRET="auth0-suscripciones-secret",
    GEMINI_API_KEY="gemini-suscripciones-sintetica",
    DJANGO_HTTPS_ENABLED=False,
)
class PruebasEstadoDeSuscripcion(CryptoTestSettingsMixin, TestCase):
    def setUp(self):
        super().setUp()
        self.basico = Plan.objects.get(slug="basico")
        self.avanzado = Plan.objects.get(slug="avanzado")
        self.usuario = get_user_model().objects.create_user(username="suscriptor")
        self.usuario.groups.add(Group.objects.get(name="usuario_suscriptor"))
        ExternalIdentity.objects.create(
            user=self.usuario,
            issuer="https://proveedor-pruebas.invalid/",
            subject="sub-suscriptor",
            name="Nombre Suscriptor",
            institution="Institución de prueba",
        )
        self.contador = 0
        self.client.force_login(self.usuario)

    def intento(self, plan):
        self.contador += 1
        return PaymentAttempt.objects.create(
            user=self.usuario,
            plan=plan,
            reference_sale=f"ref-estado-{self.contador}",
            expected_amount=plan.price,
            currency=plan.currency,
            status=PaymentAttempt.Status.APPROVED,
        )

    def periodo(self, plan, inicio, fin, estado=Subscription.Status.ACTIVE):
        return Subscription.objects.create(
            user=self.usuario,
            plan=plan,
            payment_attempt=self.intento(plan),
            starts_at=inicio,
            ends_at=fin,
            status=estado,
        )

    def test_sin_suscripcion_la_compra_empieza_ahora(self):
        _crear_suscripcion(self.intento(self.basico))

        periodo = Subscription.objects.get()
        self.assertEqual(periodo.status, Subscription.Status.ACTIVE)
        self.assertLessEqual(periodo.starts_at, timezone.now())
        self.assertTrue(suscripciones.tiene_plan(self.usuario, "basico"))

    def test_renovar_el_mismo_plan_se_encola_al_terminar_el_actual(self):
        ahora = timezone.now()
        actual = self.periodo(self.basico, ahora - timedelta(days=5), ahora + timedelta(days=25))

        _crear_suscripcion(self.intento(self.basico))

        nuevo = Subscription.objects.exclude(pk=actual.pk).get()
        self.assertEqual(nuevo.status, Subscription.Status.SCHEDULED)
        self.assertEqual(nuevo.starts_at, actual.ends_at)

    def test_plan_de_menor_precio_se_encola_y_no_corta_el_avanzado(self):
        ahora = timezone.now()
        actual = self.periodo(self.avanzado, ahora - timedelta(days=5), ahora + timedelta(days=25))

        _crear_suscripcion(self.intento(self.basico))

        actual.refresh_from_db()
        self.assertEqual(actual.ends_at, ahora + timedelta(days=25))
        nuevo = Subscription.objects.exclude(pk=actual.pk).get()
        self.assertEqual(nuevo.starts_at, actual.ends_at)
        self.assertEqual(nuevo.status, Subscription.Status.SCHEDULED)

    def test_mejora_a_plan_de_mayor_precio_empieza_de_inmediato(self):
        ahora = timezone.now()
        basico = self.periodo(self.basico, ahora - timedelta(days=5), ahora + timedelta(days=25))

        _crear_suscripcion(self.intento(self.avanzado))

        basico.refresh_from_db()
        nuevo = Subscription.objects.exclude(pk=basico.pk).get()
        self.assertEqual(nuevo.status, Subscription.Status.ACTIVE)
        self.assertLessEqual(nuevo.starts_at, timezone.now())
        self.assertGreater(nuevo.ends_at, timezone.now() + timedelta(days=27))
        self.assertLessEqual(basico.ends_at, timezone.now())
        self.assertGreater(basico.ends_at, basico.starts_at)
        self.assertTrue(suscripciones.tiene_plan(self.usuario, "avanzado"))
        self.assertEqual(
            suscripciones.suscripcion_vigente(self.usuario).plan.slug, "avanzado"
        )

    def test_periodo_encolado_concede_acceso_cuando_llega_su_inicio(self):
        ahora = timezone.now()
        self.periodo(
            self.avanzado,
            ahora - timedelta(hours=1),
            ahora + timedelta(days=30),
            estado=Subscription.Status.SCHEDULED,
        )

        self.assertTrue(suscripciones.tiene_suscripcion_vigente(self.usuario))
        self.assertTrue(suscripciones.tiene_plan(self.usuario, "avanzado"))
        self.assertEqual(self.client.get("/documentos/").status_code, 200)

    def test_periodo_futuro_o_vencido_no_concede_acceso(self):
        ahora = timezone.now()
        self.periodo(self.avanzado, ahora - timedelta(days=60), ahora - timedelta(days=30))
        self.periodo(
            self.avanzado,
            ahora + timedelta(days=1),
            ahora + timedelta(days=31),
            estado=Subscription.Status.SCHEDULED,
        )

        self.assertFalse(suscripciones.tiene_suscripcion_vigente(self.usuario))
        self.assertEqual(self.client.get("/documentos/").status_code, 403)

    def test_estado_calcula_dias_restantes_y_aviso_de_vencimiento(self):
        ahora = timezone.now()
        self.periodo(self.basico, ahora - timedelta(days=27), ahora + timedelta(days=3, hours=2))

        estado = suscripciones.estado_suscripcion(self.usuario)

        self.assertEqual(estado["dias_restantes"], 4)
        self.assertTrue(estado["vence_pronto"])
        self.assertIsNone(estado["siguiente"])

    def test_no_hay_aviso_si_el_siguiente_periodo_ya_cubre(self):
        ahora = timezone.now()
        actual = self.periodo(self.basico, ahora - timedelta(days=27), ahora + timedelta(days=3))
        self.periodo(
            self.basico, actual.ends_at, actual.ends_at + timedelta(days=30),
            estado=Subscription.Status.SCHEDULED,
        )

        estado = suscripciones.estado_suscripcion(self.usuario)

        self.assertFalse(estado["vence_pronto"])
        self.assertEqual(estado["siguiente"].plan.slug, "basico")

    def test_no_hay_aviso_con_mucho_tiempo_restante(self):
        ahora = timezone.now()
        self.periodo(self.basico, ahora - timedelta(days=1), ahora + timedelta(days=29))

        self.assertFalse(suscripciones.estado_suscripcion(self.usuario)["vence_pronto"])

    def test_pagina_de_planes_muestra_plan_vencimiento_y_siguiente(self):
        ahora = timezone.now()
        actual = self.periodo(self.basico, ahora - timedelta(days=5), ahora + timedelta(days=25))
        self.periodo(
            self.avanzado, actual.ends_at, actual.ends_at + timedelta(days=30),
            estado=Subscription.Status.SCHEDULED,
        )

        pagina = self.client.get("/suscripciones/")

        self.assertContains(pagina, "Tu plan: Básico")
        self.assertContains(pagina, actual.ends_at.astimezone().strftime("%d/%m/%Y"))
        self.assertContains(pagina, "Después sigue el plan Avanzado")
        self.assertContains(pagina, "empieza de inmediato")

    def test_pagina_de_planes_sin_suscripcion(self):
        pagina = self.client.get("/suscripciones/")

        self.assertContains(pagina, "No tienes una suscripción vigente.")
        self.assertNotContains(pagina, "empieza de inmediato")

    def test_consultas_avisa_cuando_el_plan_esta_por_vencer(self):
        ahora = timezone.now()
        self.periodo(self.basico, ahora - timedelta(days=27), ahora + timedelta(days=3))

        pagina = self.client.get("/")

        self.assertContains(pagina, "Tu plan Básico vence el")
        self.assertContains(pagina, "Renovar")

    def test_consultas_no_avisa_con_plan_lejos_de_vencer(self):
        ahora = timezone.now()
        self.periodo(self.basico, ahora - timedelta(days=1), ahora + timedelta(days=29))

        self.assertNotContains(self.client.get("/"), "vence el")
