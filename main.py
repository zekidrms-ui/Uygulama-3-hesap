####
#ZD HESAP UYGULAMASIDIR
import json
import math
import datetime
import os
import shutil
import glob
#import pandas as pd
from kivy.app import App
from kivy.uix.floatlayout import FloatLayout
from kivy.uix.button import Button
from kivy.uix.label import Label
from kivy.uix.textinput import TextInput
from kivy.uix.spinner import Spinner
from kivy.core.window import Window

# Klavye açılınca yazılan kutu klavyenin üstünde görünsün
Window.softinput_mode = "below_target"
from kivy.utils import get_color_from_hex
from kivy.graphics import Color, Rectangle, RoundedRectangle, Line
from kivy.uix.popup import Popup
from kivy.uix.boxlayout import BoxLayout
from kivy.clock import Clock
from kivy.uix.filechooser import FileChooserListView
from kivy.utils import platform
from kivy.uix.scrollview import ScrollView

class RoundedButton(Button):
    def __init__(self, **kwargs):
        # Orijinal rengi al ve sakla
        self.real_background_color = kwargs.get('background_color', [0.2, 0.6, 0.8, 1])
        # Kivy'nin varsayılan çizimini iptal et
        kwargs['background_normal'] = ''
        kwargs['background_down'] = ''
        kwargs['background_color'] = (0, 0, 0, 0)
        super(RoundedButton, self).__init__(**kwargs)
        
        with self.canvas.before:
            self.canvas_color = Color(rgba=self.real_background_color)
            self.rect = RoundedRectangle(pos=self.pos, size=self.size, radius=[20,])
        
        self.bind(pos=self.update_rect, size=self.update_rect)

    def update_rect(self, *args):
        self.rect.pos = self.pos
        self.rect.size = self.size
        # Butonun yüksekliğinin yarısı kadar radius vererek tam oval yapıyoruz
        self.rect.radius = [self.height / 3]

    def on_state(self, instance, value):
        if value == 'down':
            self.canvas_color.rgba = [c * 0.8 for c in self.real_background_color[:3]] + [self.real_background_color[3]]
        else:
            self.canvas_color.rgba = self.real_background_color

class RoundedSpinner(Spinner):
    def __init__(self, **kwargs):
        self.real_background_color = kwargs.get('background_color', [0.2, 0.6, 0.8, 1])
        kwargs['background_normal'] = ''
        kwargs['background_down'] = ''
        kwargs['background_color'] = (0, 0, 0, 0)
        super(RoundedSpinner, self).__init__(**kwargs)
        
        with self.canvas.before:
            self.canvas_color = Color(rgba=self.real_background_color)
            self.rect = RoundedRectangle(pos=self.pos, size=self.size, radius=[20,])
        
        self.bind(pos=self.update_rect, size=self.update_rect)

    def update_rect(self, *args):
        self.rect.pos = self.pos
        self.rect.size = self.size
        self.rect.radius = [self.height / 2]

    def on_state(self, instance, value):
        if value == 'down':
            self.canvas_color.rgba = [c * 0.8 for c in self.real_background_color[:3]] + [self.real_background_color[3]]
        else:
            self.canvas_color.rgba = self.real_background_color

# ===== SATIR AYIRAÇ (LİSTELERDE SATIRLAR ARASI ÇİZGİ) =====
AYIRAC_RENK = (1, 0.45, 0.45, 0.65)
AYIRAC_KALINLIK = 1.4

def ayirac_ekle(widget, renk=None, kalinlik=None):
    """Satırın alt kenarına ince ayraç çizgisi çizer (ekran görüntüsünde de çıkar)."""
    if getattr(widget, '_ayirac_grup', None) is not None:
        return widget
    renk = renk or AYIRAC_RENK
    kalinlik = kalinlik or AYIRAC_KALINLIK
    with widget.canvas.after:
        c = Color(*renk)
        r = Rectangle(pos=(widget.x, widget.y), size=(widget.width, kalinlik))
    widget._ayirac_grup = (c, r)

    def _guncelle(inst, *a):
        r.pos = (inst.x, inst.y)
        r.size = (inst.width, kalinlik)
    widget.bind(pos=_guncelle, size=_guncelle)
    # Yerleşim bittikten sonra bir kez daha hesapla (ilk boyut 100x100 kalmasın)
    Clock.schedule_once(lambda dt: _guncelle(widget), 0)
    Clock.schedule_once(lambda dt: _guncelle(widget), 0.3)
    return widget

def ayirac_kaldir(widget):
    """Ana satırın altındaki çizgiyi kaldırır (alt satırlar varsa çizgi grubun sonuna konur)."""
    g = getattr(widget, '_ayirac_grup', None)
    if g is not None:
        try:
            widget.canvas.after.remove(g[0])
            widget.canvas.after.remove(g[1])
        except Exception:
            pass
        widget._ayirac_grup = None
    return widget

def taksit_silindi_mi(odeme_durumu, aciklama):
    """Taksit 'ana' kaydı silinmiş (is_deleted) ise True döner."""
    try:
        for o in odeme_durumu:
            if o.get('aciklama') == aciklama and o.get('tip') == 'ana' and o.get('is_deleted'):
                return True
    except Exception:
        pass
    return False

def tr_lower(text):
    if not text:
        return ""
    return text.replace('İ', 'i').replace('I', 'ı').lower()

def get_external_storage_path():
    if platform == 'android':
        try:
            from android.storage import primary_external_storage_path
            return primary_external_storage_path()
        except ImportError:
            return os.path.expanduser('~')
    return os.path.expanduser('~')

try:
    from android.permissions import request_permissions, Permission
    from android.storage import app_storage_path
    ANDROID = True
except ImportError:
    ANDROID = False

try:
    from android_intent import Intent, Activity
    INTENT_AVAILABLE = True
except ImportError:
    INTENT_AVAILABLE = False

Window.fullscreen = 'auto'
Window.clearcolor = get_color_from_hex('#F8F9FA')

class KlasorSecimPopup(Popup):
    def __init__(self, callback, **kwargs):
        super().__init__(**kwargs)
        self.callback = callback
        self.title = 'Yedek Klasörü Seçin'
        self.size_hint = (0.9, 0.9)
        layout = BoxLayout(orientation='vertical')
        self.file_chooser = FileChooserListView(
            path=get_external_storage_path(),
            dirselect=True,
            filters=[]
        )
        layout.add_widget(self.file_chooser)
        button_layout = BoxLayout(size_hint_y=None, height=100)
        btn_iptal = RoundedButton(text='İptal')
        btn_sec = RoundedButton(text='Seç')
        btn_iptal.bind(on_press=self.dismiss)
        btn_sec.bind(on_press=self.select_folder)
        button_layout.add_widget(btn_iptal)
        button_layout.add_widget(btn_sec)
        layout.add_widget(button_layout)
        self.content = layout

    def select_folder(self, instance):
        if self.file_chooser.selection:
            selected_path = self.file_chooser.selection[0]
            if os.path.isdir(selected_path):
                self.callback(selected_path)
                self.dismiss()
            else:
                selected_path = os.path.dirname(self.file_chooser.selection[0])
                self.callback(selected_path)
                self.dismiss()
        else:
            selected_path = self.file_chooser.path
            self.callback(selected_path)
            self.dismiss()

class MainApp(App):
#*  
    def capture_scroll_content(self, target_widget, title_text, t_odenen=0, t_odenecek=0, t_kalan=0):
        """Ekran görüntüsü alır - scrollview içeriğini PNG olarak kaydeder"""
        try:
            if hasattr(self, 'secilen_kisi') and self.secilen_kisi:
                ad_soyad = self.secilen_kisi.get('ad_soyad', 'Bilinmiyor')
                sinif = self.secilen_kisi.get('sinif', '')
                grup = self.secilen_kisi.get('grup', '')
            else:
                ad_soyad = self.ad_soyad_input.text if hasattr(self, 'ad_soyad_input') else 'Bilinmiyor'
                sinif = self.sinif_spinner.text if hasattr(self, 'sinif_spinner') else ''
                grup = self.grup_spinner.text if hasattr(self, 'grup_spinner') else ''
    
            if title_text == 'ÖĞRENCİ LİSTESİ':
                bilgi_metni = "ÖĞRENCİ LİSTESİ VE AYLIK TAKSİTLER"
            else:
                bilgi_metni = f"{ad_soyad} | {sinif}/{grup} - {title_text}"
    
            with target_widget.canvas.before:
                self.full_bg_color = Color(1, 1, 1, 1)
                self.full_bg_rect = Rectangle(size=target_widget.size, pos=target_widget.pos)
    
            def update_rect(instance, value):
                self.full_bg_rect.pos = instance.pos
                self.full_bg_rect.size = instance.size
            target_widget.bind(pos=update_rect, size=update_rect)
    
            bilgi_label = Label(
                text=bilgi_metni,
                size_hint_y=None,
                height=120,
                color=(0, 0, 0, 1),
                bold=True,
                font_size='20sp',
                halign='center',
                valign='middle'
            )
            bilgi_label.bind(size=bilgi_label.setter('text_size'))
            with bilgi_label.canvas.before:
                Color(1, 1, 1, 1)
                self.rect_bg = Rectangle(size=bilgi_label.size, pos=bilgi_label.pos)
            bilgi_label.bind(pos=lambda inst, pos: setattr(self.rect_bg, 'pos', pos),
                            size=lambda inst, size: setattr(self.rect_bg, 'size', size))
    
            header_row = FloatLayout(size_hint_y=None, height=80)
            with header_row.canvas.before:
                Color(0.9, 0.9, 0.9, 1)
                self.rect_bg_header = Rectangle(size=header_row.size, pos=header_row.pos)
            header_row.bind(pos=lambda inst, pos: setattr(self.rect_bg_header, 'pos', pos),
                           size=lambda inst, size: setattr(self.rect_bg_header, 'size', size))
    
            headers = ['Tarih', 'İzah', 'Ödenen']
            toplam_row = FloatLayout(size_hint_y=None, height=100)
            with toplam_row.canvas.before:
                Color(0.95, 0.95, 0.95, 1)
                self.rect_bg_toplam = Rectangle(size=toplam_row.size, pos=toplam_row.pos)
            toplam_row.bind(pos=lambda inst, pos: setattr(self.rect_bg_toplam, 'pos', pos),
                           size=lambda inst, size: setattr(self.rect_bg_toplam, 'size', size))
        
            if title_text == 'ÖĞRENCİ LİSTESİ':
                toplam_row.add_widget(Label(text='TOPLAM AYLIK:', size_hint=(0.4, 1), pos_hint={'x': 0.05, 'y': 0}, color=(0,0,0,1), font_size='16sp', bold=True, halign='left'))
                toplam_row.add_widget(Label(text=str(int(t_odenen)) + ' ₺', size_hint=(0.4, 1), pos_hint={'x': 0.5, 'y': 0}, color=(0.2,0.6,0.2,1), font_size='16sp', bold=True, halign='right'))
            else:
                toplam_row.add_widget(Label(text='TOPLAM', size_hint=(0.18, 1), pos_hint={'x': 0.05, 'y': 0}, color=(0,0,0,1), font_size='16sp', bold=True, halign='center'))
                toplam_row.add_widget(Label(text=str(int(t_odenen)), size_hint=(0.16, 1), pos_hint={'x': 0.45, 'y': 0}, color=(0.2,0.6,0.2,1), font_size='16sp', bold=True, halign='center'))
                toplam_row.add_widget(Label(text=str(int(t_odenecek)), size_hint=(0.16, 1), pos_hint={'x': 0.61, 'y': 0}, color=(0.8,0.2,0.2,1), font_size='16sp', bold=True, halign='center'))
                toplam_row.add_widget(Label(text=str(int(t_kalan)), size_hint=(0.18, 1), pos_hint={'x': 0.77, 'y': 0}, color=(0.8,0.6,0.2,1), font_size='16sp', bold=True, halign='center'))
        
            existing_children = list(target_widget.children)
            target_widget.clear_widgets()
            target_widget.add_widget(header_row)
            target_widget.add_widget(bilgi_label)
            for child in reversed(existing_children):
                target_widget.add_widget(child)
            target_widget.add_widget(toplam_row)
        
            def do_capture(dt):
                try:
                    target_widget.do_layout()
                    backup_dir = getattr(self, 'backup_path', 'backup')
                    save_dir = os.path.join(backup_dir, "ödemeler")
                    if not os.path.exists(save_dir):
                        os.makedirs(save_dir, exist_ok=True)
        
                    kisi_ad_safe = ad_soyad.replace(" ", "_")
                    timestamp = datetime.datetime.now().strftime('%Y%m%d_%H%M')
                    filename = f"Odeme_{kisi_ad_safe}_{timestamp}.png"
                    save_path = os.path.join(save_dir, filename)
        
                    target_widget.export_to_png(save_path)
        
                    target_widget.remove_widget(header_row)
                    target_widget.remove_widget(bilgi_label)
                    target_widget.remove_widget(toplam_row)
                    target_widget.unbind(pos=update_rect, size=update_rect)
                    target_widget.canvas.before.clear()
        
                    if platform == 'android':
                        try:
                            from jnius import autoclass
                            PythonActivity = autoclass('org.kivy.android.PythonActivity')
                            Intent = autoclass('android.content.Intent')
                            Uri = autoclass('android.net.Uri')
                            File = autoclass('java.io.File')
                            file = File(save_path)
                            intent = Intent(Intent.ACTION_MEDIA_SCANNER_SCAN_FILE)
                            intent.setData(Uri.fromFile(file))
                            PythonActivity.mActivity.sendBroadcast(intent)
                        except Exception as scan_error:
                            print(f"Medya tarama hatası: {scan_error}")
        
                    popup = Popup(
                        title='BAŞARILI - KAYDEDİLDİ',
                        content=Label(text=f"Dosya: {filename}\n\nKonum: {save_dir}", halign='center', font_size='14sp'),
                        size_hint=(0.9, 0.4)
                    )
                    popup.open()
                except Exception as e:
                    try:
                        target_widget.remove_widget(header_row)
                        target_widget.remove_widget(bilgi_label)
                        target_widget.remove_widget(toplam_row)
                    except:
                        pass
                    popup = Popup(title='Hata', content=Label(text=f"Kaydedilirken hata oluştu:\n{str(e)}"), size_hint=(0.8, 0.4))
                    popup.open()
        
            Clock.schedule_once(do_capture, 0.5)
        
        except Exception as e:
            popup = Popup(title='Hata', content=Label(text=f"İşlem başlatılamadı:\n{str(e)}"), size_hint=(0.8, 0.4))
            popup.open()
##*
    def _load_data(self):
        if not os.path.exists(self.data_file):
            return []
        try:
            with open(self.data_file, 'r', encoding='utf-8') as f:
                data = json.load(f)
                return data if isinstance(data, list) else []
        except:
            return []

    def _save_data(self, data_list):
        try:
            with open(self.data_file, 'w', encoding='utf-8') as f:
                json.dump(data_list, f, ensure_ascii=False, indent=4)
            return True
        except Exception as e:
            print(f"Kaydetme hatası: {e}")
            return False

    def _update_person_in_list(self, person_data):
        if not hasattr(self, 'kisi_listesi'):
            self.kisi_listesi = self._load_data()
        
        found = False
        for i, kisi in enumerate(self.kisi_listesi):
            if (kisi.get('ad_soyad') == person_data.get('ad_soyad') and 
                kisi.get('sinif') == person_data.get('sinif') and 
                kisi.get('grup') == person_data.get('grup')):
                self.kisi_listesi[i] = person_data
                found = True
                break
        if not found:
            self.kisi_listesi.append(person_data)
        self._save_data(self.kisi_listesi)

    def _get_current_month_debt(self, kisi_verisi, secili_ay=None, secili_yil=None):

        bugun = datetime.datetime.now()
        curr_ay = secili_ay if secili_ay is not None else bugun.month
        curr_yil = secili_yil if secili_yil is not None else (bugun.year % 100)
        
        toplam_aylik_borc = 0
        borc_var_mi = False
        
        odeme_durumu = kisi_verisi.get('odeme_durumu', [])
        if not isinstance(odeme_durumu, list):
            odeme_durumu = []

        # İşlenen taksit açıklamalarını takip etmek için (çift sayımı önlemek için)
        islenen_aciklamalar = set()

        # 1. Peşinat kontrolü
        p_ay = int(kisi_verisi.get('pesinat_ay', 1))
        p_yil = int(kisi_verisi.get('pesinat_yil', 25))
        if curr_ay == p_ay and curr_yil == p_yil:
            pesinat_tutar = int(float(kisi_verisi.get('pesinat_tutar', 0)))
            # Özel peşinat tutarı var mı?
            for o in odeme_durumu:
                if o.get('aciklama') == "peşinat" and o.get('tip') == 'ana':
                    pesinat_tutar = int(float(o.get('orijinal_tutar', pesinat_tutar)))
                    break
            
            odenen_pesinat = sum(int(float(o.get('odenen', 0))) for o in odeme_durumu if o.get('aciklama') == "peşinat")
            kalan_pesinat = pesinat_tutar - odenen_pesinat
            if kalan_pesinat > 0:
                toplam_aylik_borc += kalan_pesinat
                borc_var_mi = True
            islenen_aciklamalar.add("peşinat")
            
        # 2. Otomatik Taksitler
        b_ay = int(kisi_verisi.get('taksit_baslangic_ay', 1))
        b_yil = int(kisi_verisi.get('taksit_baslangic_yil', 25))
        bt_ay = int(kisi_verisi.get('taksit_bitis_ay', 12))
        bt_yil = int(kisi_verisi.get('taksit_bitis_yil', 25))
        
        if b_yil == bt_yil: t_sayisi = bt_ay - b_ay + 1
        else: t_sayisi = (12 - b_ay + 1) + (bt_ay) + (bt_yil - b_yil - 1) * 12
            
        t_tutar = int(float(kisi_verisi.get('taksitleme_tutari', 0)))
        if t_tutar == 0: t_tutar = int(float(kisi_verisi.get('hesaplanan_tutar', 0)))
            
        temp_ay, temp_yil = b_ay, b_yil
        for i in range(t_sayisi):
            if temp_ay == curr_ay and temp_yil == curr_yil:
                aciklama_str = f"taksit {i+1}"
                is_deleted = False
                gercek_t_tutar = t_tutar
                for o in odeme_durumu:
                    if o.get('aciklama') == aciklama_str and o.get('tip') == 'ana':
                        if o.get('is_deleted'): is_deleted = True
                        else: gercek_t_tutar = int(float(o.get('orijinal_tutar', t_tutar)))
                        break
                
                if not is_deleted:
                    odenen_taksit = sum(int(float(o.get('odenen', 0))) for o in odeme_durumu if o.get('aciklama') == aciklama_str)
                    kalan_taksit = gercek_t_tutar - odenen_taksit
                    if kalan_taksit > 0:
                        toplam_aylik_borc += kalan_taksit
                        borc_var_mi = True
                islenen_aciklamalar.add(aciklama_str)
            
            temp_ay += 1
            if temp_ay > 12:
                temp_ay = 1
                temp_yil += 1

        # 3. Manuel Eklenen Taksitler (veya listede olmayanlar)
        for o in odeme_durumu:
            if o.get('tip') == 'ana' and not o.get('is_deleted'):
                aciklama = o.get('aciklama', '')
                if aciklama not in islenen_aciklamalar:
                    # Tarih kontrolü
                    try:
                        t_parca = o.get('tarih', '').split('.')
                        o_ay = int(t_parca[1])
                        o_yil = int(t_parca[2])
                        if o_ay == curr_ay and o_yil == curr_yil:
                            ana_tutar = int(float(o.get('orijinal_tutar', 0)))
                            odenen_tutar = sum(int(float(x.get('odenen', 0))) for x in odeme_durumu if x.get('aciklama') == aciklama)
                            kalan = ana_tutar - odenen_tutar
                            if kalan > 0:
                                toplam_aylik_borc += kalan
                                borc_var_mi = True
                    except: pass
                
        return max(0, toplam_aylik_borc), borc_var_mi

    def on_back_button(self, window, key, *args):
        # Keycode 27 (Escape) Android geri tuşuna karşılık gelir
        if key == 27:
            # Eğer herhangi bir popup açıksa, o popup'ı kapatmayı deneyebiliriz.
            # Ancak çıkış onayı için doğrudan kendi popup'ımızı gösterelim.
            # self.exit_popup'ın açık olup olmadığını kontrol etmek yerine,
            # Kivy'nin Window.children'ını kontrol ederek başka bir popup'ın açık olup olmadığını kontrol edebiliriz.
            # Basitlik ve güvenilirlik için sadece çıkış popup'ını gösteriyoruz.
            self.show_exit_popup()
            return True # Olayı tüket, varsayılan davranışı engelle
        return False # Diğer olayların işlenmesine izin ver

    def show_exit_popup(self):
        # Eğer çıkış popup'ı zaten açıksa, tekrar açmayı engelle
        if hasattr(self, '_exit_popup') and self._exit_popup.is_open:
            return

        content = BoxLayout(orientation='vertical', padding=20, spacing=20)
        content.add_widget(Label(text='Programdan çıkıyorsunuz?', font_size='18sp', color=self.text_light))
        
        button_layout = BoxLayout(size_hint_y=None, height=120, spacing=10)
        
        btn_evet = RoundedButton(text='Evet', background_color=self.danger_color, color=self.text_light)
        btn_hayir = RoundedButton(text='Hayır', background_color=self.success_color, color=self.text_light)
        
        button_layout.add_widget(btn_hayir)
        button_layout.add_widget(btn_evet)
        
        content.add_widget(button_layout)
        
        # Popup'ı _exit_popup olarak tanımlayarak diğer popup'larla karışmasını önleyelim
        self._exit_popup = Popup(
            title='Çıkış Onayı', 
            content=content, 
            size_hint=(0.7, 0.4), 
            auto_dismiss=False
        )
        
        def cikis_yap(instance):
            self._exit_popup.dismiss()
            App.get_running_app().stop()

        def iptal_et(instance):
            self._exit_popup.dismiss()
            # Popup kapandıktan sonra referansı temizle
            if hasattr(self, '_exit_popup'):
                del self._exit_popup

        btn_evet.bind(on_press=cikis_yap)
        btn_hayir.bind(on_press=iptal_et)
        
        # Popup kapandığında referansı temizlemek için bir bind daha ekleyelim
        def on_dismiss(instance):
            if hasattr(self, '_exit_popup'):
                del self._exit_popup
        
        self._exit_popup.bind(on_dismiss=on_dismiss)
        self._exit_popup.open()

    def get_days_in_month(self, month, year):
        try:
            month = int(month)
            year = int(year)
            if year < 100:
                year += 2000
            if month == 12:
                next_month = 1
                next_year = year + 1
            else:
                next_month = month + 1
                next_year = year
            last_day = datetime.date(next_year, next_month, 1) - datetime.timedelta(days=1)
            return last_day.day
        except (ValueError, TypeError):
            return 31
        except Exception:
            return 31

    def update_day_spinners(self, instance, value):
        try:
            ay1 = self.tarih1_ay_spinner.text
            yil1 = self.tarih1_yil_spinner.text
            max_gun1 = self.get_days_in_month(ay1, yil1)
            new_values1 = [f"{i:02d}" for i in range(1, max_gun1 + 1)]
            self.tarih1_gun_spinner.values = new_values1
            if int(self.tarih1_gun_spinner.text) > max_gun1:
                self.tarih1_gun_spinner.text = f"{max_gun1:02d}"
        except (ValueError, AttributeError, KeyError):
            pass
        try:
            ay2 = self.tarih2_ay_spinner.text
            yil2 = self.tarih2_yil_spinner.text
            max_gun2 = self.get_days_in_month(ay2, yil2)
            new_values2 = [f"{i:02d}" for i in range(1, max_gun2 + 1)]
            self.tarih2_gun_spinner.values = new_values2
            if int(self.tarih2_gun_spinner.text) > max_gun2:
                self.tarih2_gun_spinner.text = f"{max_gun2:02d}"
        except (ValueError, AttributeError, KeyError):
            pass
#**
    def _hesapla_kisi_bakiyesi(self, kisi_verisi):
        if not kisi_verisi:
            return 0, 0, 0
        toplam_odenecek = 0
        toplam_odenen = 0
        odeme_durumu = kisi_verisi.get('odeme_durumu', [])
        if not isinstance(odeme_durumu, list):
            odeme_durumu = []
        
        # A) PEŞİNAT - Önce manuel ana kayıtları kontrol et
        pesinat_tarih = f"{kisi_verisi.get('pesinat_gun', 1)}.{kisi_verisi.get('pesinat_ay', 1)}.{kisi_verisi.get('pesinat_yil', 25)}"
        pesinat_tutar = kisi_verisi.get('pesinat_tutar', 0)
        pesinat_silindi = False
        
        for odeme in odeme_durumu:
            if odeme.get('aciklama') == "peşinat" and odeme.get('tip') == 'ana':
                if odeme.get('is_deleted'):
                    pesinat_silindi = True
                    pesinat_tutar = 0
                else:
                    pesinat_tutar = odeme.get('orijinal_tutar', pesinat_tutar)
                break
        
        if not pesinat_silindi and pesinat_tutar > 0:
            toplam_odenecek += pesinat_tutar
        
        # B) TAKSİTLER - MANUEL KAYITLARI ÖNCELİKLE KONTROL ET
        manuel_taksitler = {}
        for odeme in odeme_durumu:
            if odeme.get('tip') == 'ana' and odeme.get('aciklama', '').startswith('taksit'):
                aciklama = odeme.get('aciklama')
                if odeme.get('is_deleted'):
                    manuel_taksitler[aciklama] = 0
                else:
                    manuel_taksitler[aciklama] = odeme.get('orijinal_tutar', 0)
        
        # Otomatik taksitleri hesapla
        try:
            baslangic_ay = int(kisi_verisi.get('taksit_baslangic_ay', 1))
            baslangic_yil = int(kisi_verisi.get('taksit_baslangic_yil', 25))
            bitis_ay = int(kisi_verisi.get('taksit_bitis_ay', 12))
            bitis_yil = int(kisi_verisi.get('taksit_bitis_yil', 25))
            taksit_gun = int(kisi_verisi.get('taksit_gun', 1))
            varsayilan_taksit_tutari = int(float(kisi_verisi.get('taksitleme_tutari', 0)))
            if varsayilan_taksit_tutari == 0:
                varsayilan_taksit_tutari = int(float(kisi_verisi.get('hesaplanan_tutar', 0)))
            
            if baslangic_yil == bitis_yil:
                taksit_sayisi = bitis_ay - baslangic_ay + 1
                if taksit_sayisi < 0:
                    taksit_sayisi = 0
            else:
                yil_farki = bitis_yil - baslangic_yil
                if yil_farki == 1:
                    taksit_sayisi = (12 - baslangic_ay + 1) + bitis_ay
                else:
                    taksit_sayisi = (12 - baslangic_ay + 1) + bitis_ay + ((yil_farki - 1) * 12)
            
            current_ay, current_yil = baslangic_ay, baslangic_yil
            for taksit_no in range(taksit_sayisi):
                aciklama = f"taksit {taksit_no+1}"
                
                if aciklama in manuel_taksitler:
                    toplam_odenecek += manuel_taksitler[aciklama]
                else:
                    toplam_odenecek += varsayilan_taksit_tutari
                
                current_ay += 1
                if current_ay > 12:
                    current_ay = 1
                    current_yil += 1
        except Exception as e:
            print(f"Taksit hesaplama hatası: {e}")
        
        # C) Toplam Ödenen Tutarı Hesapla
        for odeme in odeme_durumu:
            odenen_tutar = odeme.get('odenen', 0)
            if odenen_tutar <= 0:
                continue
            
            is_parent_deleted = False
            p_aciklama = odeme.get('aciklama')
            
            if odeme.get('tip') != 'ana':
                for ana in odeme_durumu:
                    if ana.get('tip') == 'ana' and ana.get('aciklama') == p_aciklama:
                        if ana.get('is_deleted'):
                            is_parent_deleted = True
                        break
            
            if not is_parent_deleted:
                toplam_odenen += odenen_tutar
        
        # D) Kalanı Hesapla
        kalan_borc = toplam_odenecek - toplam_odenen
        if kalan_borc < 0:
            kalan_borc = 0
        
        return toplam_odenecek, toplam_odenen, kalan_borc
#***
    def duzelt_tek_satir_tutari(self, aciklama, tarih):
        # Mevcut orijinal tutarı bul
        if aciklama == "peşinat":
            varsayilan_tutar = self.secilen_kisi.get('pesinat_tutar', 0)
        else:
            varsayilan_tutar = int(float(self.secilen_kisi.get('taksitleme_tutari', 0)))
            if varsayilan_tutar == 0:
                varsayilan_tutar = int(float(self.secilen_kisi.get('hesaplanan_tutar', 0)))
        
        # odeme_durumu içinde bu satıra ait özel orijinal_tutar var mı?
        ozel_tutar = None
        for odeme in self.secilen_kisi.get('odeme_durumu', []):
            if odeme.get('aciklama') == aciklama and odeme.get('tarih') == tarih and odeme.get('tip') == 'ana':
                ozel_tutar = odeme.get('orijinal_tutar', varsayilan_tutar)
                break
        mevcut_tutar = ozel_tutar if ozel_tutar is not None else varsayilan_tutar
        
        content = BoxLayout(orientation='vertical', padding=20, spacing=10)
        title = Label(text=f"{aciklama} Düzenle", size_hint_y=None, height=40, font_size='16sp', bold=True)
        content.add_widget(title)
        
        # Tarih seçimi için spinner'lar
        tarih_layout = BoxLayout(size_hint_y=None, height=80, spacing=5)
        try:
            t_parca = tarih.split('.')
            d_gun, d_ay, d_yil = t_parca[0], t_parca[1], t_parca[2]
        except:
    
            bugun = datetime.datetime.now()
            d_gun, d_ay, d_yil = f"{bugun.day:02d}", f"{bugun.month:02d}", f"{bugun.year % 100:02d}"
            
        gun_spinner = RoundedSpinner(text=d_gun, values=[f"{i:02d}" for i in range(1,32)], size_hint_x=0.3)
        ay_spinner = RoundedSpinner(text=d_ay, values=[f"{i:02d}" for i in range(1,13)], size_hint_x=0.3)
        yil_spinner = RoundedSpinner(text=d_yil, values=[f"{i:02d}" for i in range(25,33)], size_hint_x=0.4)
        tarih_layout.add_widget(gun_spinner)
        tarih_layout.add_widget(ay_spinner)
        tarih_layout.add_widget(yil_spinner)
        content.add_widget(Label(text="Tarih (G/A/Y):", size_hint_y=None, height=40))
        content.add_widget(tarih_layout)
        
        content.add_widget(Label(text="Tutar:", size_hint_y=None, height=40))
        input_tutar = TextInput(
            text=str(mevcut_tutar),
            multiline=False,
            input_type='number',
            hint_text="Yeni tutar",
            font_size='16sp'
        )
        content.add_widget(input_tutar)
        
        button_layout = BoxLayout(size_hint_y=None, height=100, spacing=10)
        btn_kaydet = RoundedButton(text='Güncelle', size_hint_x=0.33, background_color=self.success_color)
        btn_sil = RoundedButton(text='Sil', size_hint_x=0.33, background_color=self.danger_color)
        btn_vazgec = RoundedButton(text='Vazgeç', size_hint_x=0.33)
        
        button_layout.add_widget(btn_kaydet)
        button_layout.add_widget(btn_sil)
        button_layout.add_widget(btn_vazgec)
        content.add_widget(button_layout)
        
        popup = Popup(title='Taksit Düzenle', content=content, size_hint=(0.8, 0.7), auto_dismiss=False)
        
        def kaydet_tutar(instance):
            try:
                yeni_tutar = int(input_tutar.text or 0)
                if yeni_tutar < 0:
                    raise ValueError("Tutar negatif olamaz!")
                
                yeni_tarih = f"{gun_spinner.text}.{ay_spinner.text}.{yil_spinner.text}"
                
                # Mevcut veriyi al
                odeme_durumu = self.secilen_kisi.get('odeme_durumu', [])
                if not isinstance(odeme_durumu, list):
                    odeme_durumu = []
                
                # Mevcut ana satır kaydını bul ve güncelle
                guncellendi = False
                for odeme in odeme_durumu:
                    # Hem açıklama hem tarih eşleşmeli (eski tarih ile arıyoruz)
                    if odeme.get('aciklama') == aciklama and odeme.get('tarih') == tarih and odeme.get('tip') == 'ana':
                        odeme['orijinal_tutar'] = yeni_tutar
                        odeme['tarih'] = yeni_tarih
                        guncellendi = True
                        break
                
                if not guncellendi:
                    # Eğer ana kayıt yoksa (otomatik taksitse), yeni bir ana kayıt oluştur
    
                    odeme_durumu.append({
                        "id": f"ana_{aciklama}_{yeni_tarih}_{datetime.datetime.now().strftime('%H%M%S')}",
                        "tarih": yeni_tarih,
                        "aciklama": aciklama,
                        "odenen": 0,
                        "orijinal_tutar": yeni_tutar,
                        "tip": "ana"
                    })
                
                # Bu taksite ait diğer ödemelerin (tahsilatların) de tarihini güncelle
                if yeni_tarih != tarih:
                    for odeme in odeme_durumu:
                        if odeme.get('aciklama') == aciklama and odeme.get('tarih') == tarih and odeme.get('tip') != 'ana':
                            odeme['tarih'] = yeni_tarih
    
                # Veriyi geri yaz ve kaydet
                self.secilen_kisi['odeme_durumu'] = odeme_durumu
                
                # Uygulama genelindeki veriyi de güncelle (ÖNEMLİ)
                # kisi_listesi, kisi_secildi sırasında referans olarak atandığı için 
                # aslında self.secilen_kisi['odeme_durumu'] güncellemesi yeterli olmalı.
                # Ancak garantiye almak için listede de güncelleyelim.
                if hasattr(self, 'kisi_listesi'):
                    for i, kisi in enumerate(self.kisi_listesi):
                        if kisi.get('ad_soyad') == self.secilen_kisi.get('ad_soyad') and \
                           kisi.get('sinif') == self.secilen_kisi.get('sinif') and \
                           kisi.get('grup') == self.secilen_kisi.get('grup'):
                            self.kisi_listesi[i] = self.secilen_kisi
                            break
                
                # Dosyaya kaydet
                self.kaydet_odeme(None)
                
                # Popup'ı kapat
                popup.dismiss()
                
                # Ekranı yenile
                self.main_layout.clear_widgets()
                self.create_odeme_girisi_screen()
                
            except Exception as e:
                hata = Popup(title='Hata', content=Label(text=str(e)), size_hint=(0.6, 0.3))
                hata.open()
    
        def silme_onayi_popup(instance):
            onay_content = BoxLayout(orientation='vertical', padding=20, spacing=10)
            onay_content.add_widget(Label(text=f"{aciklama} ({tarih}) taksitini silmek istediğinize emin misiniz?", halign='center'))
            
            onay_buton_layout = BoxLayout(size_hint_y=None, height=80, spacing=10)
            btn_evet = RoundedButton(text='Evet', background_color=self.danger_color)
            btn_hayir = RoundedButton(text='Vazgeç')
            onay_buton_layout.add_widget(btn_evet)
            onay_buton_layout.add_widget(btn_hayir)
            onay_content.add_widget(onay_buton_layout)
            
            onay_popup = Popup(title='Silme Onayı', content=onay_content, size_hint=(0.7, 0.4))
            
            def taksiti_sil(inst):
                odeme_durumu = self.secilen_kisi.get('odeme_durumu', [])
                if not isinstance(odeme_durumu, list):
                    odeme_durumu = []
                
                found = False
                for o in odeme_durumu:
                    if o.get('aciklama') == aciklama and o.get('tarih') == tarih and o.get('tip') == 'ana':
                        o['is_deleted'] = True
                        found = True
                        break
                
                if not found:
    
                    odeme_durumu.append({
                        "id": f"ana_{aciklama}_{tarih}_{datetime.datetime.now().strftime('%H%M%S')}",
                        "tarih": tarih,
                        "aciklama": aciklama,
                        "odenen": 0,
                        "orijinal_tutar": 0,
                        "tip": "ana",
                        "is_deleted": True
                    })
                
                self.secilen_kisi['odeme_durumu'] = odeme_durumu
                
                # Uygulama genelindeki veriyi de güncelle
                if hasattr(self, 'kisi_listesi'):
                    for i, kisi in enumerate(self.kisi_listesi):
                        if kisi.get('ad_soyad') == self.secilen_kisi.get('ad_soyad'):
                            self.kisi_listesi[i] = self.secilen_kisi
                            break
                        
                self.kaydet_odeme(None)
                
                onay_popup.dismiss()
                popup.dismiss()
                
                self.main_layout.clear_widgets()
                self.create_odeme_girisi_screen()
            
            btn_evet.bind(on_press=taksiti_sil)
            btn_hayir.bind(on_press=onay_popup.dismiss)
            onay_popup.open()
    
        def vazgec(instance):
            popup.dismiss()
            
        btn_kaydet.bind(on_press=kaydet_tutar)
        btn_sil.bind(on_press=silme_onayi_popup)
        btn_vazgec.bind(on_press=vazgec)
        # Çift bind KALDIRILDI (bir tane yeterli)
        popup.open()

    def duzelt_ana_satir_tutari(self, aciklama_turu):
        # aciklama_turu: "peşinat" ya da "taksit X"
        content = BoxLayout(orientation='vertical', padding=20, spacing=10)
        title = Label(text=f"{aciklama_turu} Tutarını Düzenle", size_hint_y=None, height=40, font_size='16sp', bold=True)
        content.add_widget(title)
    
        if aciklama_turu == "peşinat":
            mevcut_tutar = self.secilen_kisi.get('pesinat_tutar', 0)
        else:
            mevcut_tutar = int(float(self.secilen_kisi.get('taksitleme_tutari', 0)))
            if mevcut_tutar == 0:
                mevcut_tutar = int(float(self.secilen_kisi.get('hesaplanan_tutar', 0)))
    
        input_tutar = TextInput(
            text=str(mevcut_tutar),
            multiline=False,
            input_type='number',
            hint_text="Yeni tutar",
            font_size='16sp'
        )
        content.add_widget(input_tutar)
    
        button_layout = BoxLayout(size_hint_y=None, height=50, spacing=10)
        btn_kaydet = RoundedButton(text='Düzenle', size_hint_x=0.5)
        btn_vazgec = RoundedButton(text='Vazgeç', size_hint_x=0.5, background_color=self.danger_color)
        button_layout.add_widget(btn_kaydet)
        button_layout.add_widget(btn_vazgec)
        content.add_widget(button_layout)
    
        popup = Popup(title='Tutar Düzenle', content=content, size_hint=(0.7, 0.55), auto_dismiss=False)
    
        def kaydet_tutar(instance):
            try:
                yeni_tutar = int(input_tutar.text or 0)
                if yeni_tutar < 0:
                    raise ValueError("Tutar negatif olamaz!")
                if aciklama_turu == "peşinat":
                    self.secilen_kisi['pesinat_tutar'] = yeni_tutar
                else:
                    # Tüm taksitler aynı tutara sahip, bu yüzden genel taksit tutarı değişir
                    self.secilen_kisi['taksitleme_tutari'] = yeni_tutar
                self.kaydet_odeme(None)
                self.main_layout.clear_widgets()
                self.create_odeme_girisi_screen()
                popup.dismiss()
            except Exception as e:
                hata = Popup(title='Hata', content=Label(text=str(e)), size_hint=(0.6, 0.3))
                hata.open()
    
        def vazgec(instance):
            popup.dismiss()
    
        btn_kaydet.bind(on_press=kaydet_tutar)
        btn_vazgec.bind(on_press=vazgec)
        popup.open()
    
    def ayar_dosyasi_yolu(self):
        return os.path.join(self.backup_path, "ayarlar.json")
    
    def ayarlari_yukle(self):
        if os.path.exists(self.ayar_dosyasi_yolu()):
            try:
                with open(self.ayar_dosyasi_yolu(), 'r') as f:
                    return json.load(f)
            except Exception as e:
                print(f"Ayarlar yüklenirken hata oluştu: {e}")
        return {"otomatik_yedekleme_araligi_gun": 1, "son_yedekleme_tarihi": None, "backup_path": "backup"}
    
    def ayarlari_kaydet(self, ayarlar):
        try:
            with open(self.ayar_dosyasi_yolu(), 'w') as f:
                json.dump(ayarlar, f)
        except Exception as e:
            print(f"Ayarlar kaydedilirken hata oluştu: {e}")
    
    def otomatik_yedekleme_kontrol_et(self):
        ayarlar = self.ayarlari_yukle()
        aralik_gun = ayarlar.get("otomatik_yedekleme_araligi_gun", 1)
        son_yedek_tarihi_str = ayarlar.get("son_yedekleme_tarihi")
        if aralik_gun <= 0:
            print("Otomatik yedekleme devre dışı.")
            return
        simdi = datetime.datetime.now()
        if son_yedek_tarihi_str:
            try:
                son_yedek_tarihi = datetime.datetime.fromisoformat(son_yedek_tarihi_str)
            except ValueError:
                print("Son yedekleme tarihi okunamadı, yedekleme yapılacak.")
                self.otomatik_yedekle()
                return
        else:
            print("İlk yedekleme yapılacak.")
            self.otomatik_yedekle()
            return
        gecen_sure = simdi - son_yedek_tarihi
        gecen_gun = gecen_sure.days
        if gecen_gun >= aralik_gun:
            print(f"Otomatik yedekleme zamanı geldi ({gecen_gun} gün geçti, aralık: {aralik_gun} gün).")
            self.otomatik_yedekle()
        else:
            print(f"Otomatik yedekleme zamanı değil ({gecen_gun} gün geçti, aralık: {aralik_gun} gün).")
    
    def otomatik_yedekle(self):
        ayarlar = self.ayarlari_yukle()
        backup_dir = ayarlar.get("backup_path", "backup")
        if not os.path.exists(backup_dir):
            try:
                os.makedirs(backup_dir, exist_ok=True)
            except Exception as e:
                print(f"Yedekleme dizini oluşturulamadı: {e}")
                return
        try:
            timestamp = datetime.datetime.now().strftime('%Y%m%d_%H%M')
            backup_file_name = f"backup_{timestamp}.json"
            shutil.copy(self.data_file, os.path.join(backup_dir, backup_file_name))
            print("Otomatik yedekleme tamamlandı.")
            ayarlar["son_yedekleme_tarihi"] = datetime.datetime.now().isoformat()
            self.ayarlari_kaydet(ayarlar)
        except Exception as e:
            print(f"Otomatik yedekleme sırasında hata oluştu: {e}")
    
    def show_delete_all_popup(self, instance):
        content = BoxLayout(orientation='vertical', padding=12, spacing=62)
        title = Label(text="TÜMÜNÜ SİL?", size_hint_y=None, height=60)
        content.add_widget(title)
        btn_yes = RoundedButton(text='Evet', size_hint_y=None, height=80,background_color=self.danger_color)
        btn_no = RoundedButton(text='Hayır', size_hint_y=None, height=250)
        content.add_widget(btn_yes)
        content.add_widget(btn_no)
        popup = Popup(title='Tüm Kişileri Sil', content=content, size_hint=(0.6, 0.4), auto_dismiss=False)
        def on_yes(instance):
            self.delete_all_persons()
            popup.dismiss()
            self.main_layout.clear_widgets()
            self.create_tum_kisiler_screen()
        def on_no(instance):
            popup.dismiss()
        btn_yes.bind(on_press=on_yes)
        btn_no.bind(on_press=on_no)
        popup.open()
    
    def delete_all_persons(self):
        if not os.path.exists(self.data_file):
            return
        try:
            with open(self.data_file, 'r', encoding='utf-8') as f:
                data_list = json.load(f)
                if not isinstance(data_list, list):
                    data_list = []
        except Exception as e:
            print(f"Veri okuma hatası: {e}")
            return
        filtered_list = [
            k for k in data_list 
            if k.get('ad_soyad') == 'ÜCRET_VERISI'
        ]
        with open(self.data_file, 'w', encoding='utf-8') as f:
            json.dump(filtered_list, f, ensure_ascii=False, indent=4)
        print("Tüm kişiler silindi, sadece ÜCRET_VERISI korundu.")
        popup = Popup(title='Başarılı', content=Label(text='Tüm kişiler silindi.'), size_hint=(0.6, 0.3))
        popup.open()
    
    def create_main_screen(self):
        self.main_layout.clear_widgets()
        label_danisman = Label(
            text='ZD EĞİTİM DANIŞMANI',
            size_hint=(0.9, 0.12),
            pos_hint={'x': 0.05, 'top': 0.95},
            color=self.header_text_color,
            bold=True,
            font_size='16sp',
            halign='center',
            valign='middle'
        )
        label_danisman.bind(size=label_danisman.setter('text_size'))
        with label_danisman.canvas.before:
            Color(*self.header_bg_color)
            self.rect_header = Rectangle(pos=label_danisman.pos, size=label_danisman.size)
        label_danisman.bind(
            pos=lambda instance, value: setattr(self.rect_header, 'pos', value),
            size=lambda instance, value: setattr(self.rect_header, 'size', value)
        )
        self.main_layout.add_widget(label_danisman)
        button_font_size = '18sp'
        btn_ucret = RoundedButton(
            text='Ü c r e t\nHesabı',
            size_hint=(0.3, 0.1),
            pos_hint={'x': 0.05, 'y': 0.70},
            background_color=self.primary_color,
            color=self.text_light,
            font_size=button_font_size,
            bold=True,
            halign='center'
        )
        btn_ucret.bind(on_press=self.open_ucret_hesaplama)
        self.main_layout.add_widget(btn_ucret)
        btn_ara = RoundedButton(
            text='ÖDEME\nA L',
            size_hint=(0.3, 0.1),
            pos_hint={'x': 0.35, 'y': 0.70},
            background_color=self.danger_color,
            color=self.text_light,
            halign='center',
            font_size=button_font_size,
            bold=True
        )
        btn_ara.bind(on_press=self.open_ara)
        self.main_layout.add_widget(btn_ara)
        btn_rapor = RoundedButton(
            text='Rapor',
            size_hint=(0.3, 0.1),
            pos_hint={'x': 0.65, 'y': 0.70},
            background_color=self.accent_color,
            color=self.text_light,
            font_size=button_font_size,
            bold=True
        )
        btn_rapor.bind(on_press=self.open_rapor)
        self.main_layout.add_widget(btn_rapor)
        btn_kisi_ekle = RoundedButton(
            text='Kişi\nE k l e',
            size_hint=(0.3, 0.1),
            halign='center',
            pos_hint={'x': 0.05, 'y': 0.50},
            background_color=self.secondary_color,
            color=self.text_light,
            font_size=button_font_size,
            bold=True
        )
        btn_kisi_ekle.bind(on_press=self.open_kisi_ekle)
        self.main_layout.add_widget(btn_kisi_ekle)
        btn_tum_kisiler = RoundedButton(
            text='Tüm\nKişiler',
            size_hint=(0.3, 0.1),
            pos_hint={'x': 0.35, 'y': 0.5},
            halign='center',
            background_color=self.primary_color,
            color=self.text_light,
            font_size=button_font_size,
            bold=True
        )
        btn_tum_kisiler.bind(on_press=self.open_tum_kisiler)
        self.main_layout.add_widget(btn_tum_kisiler)
        btn_yedek = RoundedButton(
            text='Yedek',
            size_hint=(0.3, 0.1),
            pos_hint={'x': 0.65, 'y': 0.5},
            background_color=self.secondary_color,
            color=self.text_light,
            font_size=button_font_size,
            bold=True
        )
        btn_yedek.bind(on_press=self.open_yedek)
        self.main_layout.add_widget(btn_yedek)
    
        # YENİ BUTON: Öğrenciler
        btn_ogrenciler = RoundedButton(
            text='Öğrenciler\nDevam E.',
            size_hint=(0.30, 0.1),
            pos_hint={'x': 0.05, 'y': 0.35},
            background_color=self.accent_color,
            color=self.text_light,
            halign='center',
            font_size=button_font_size,
            bold=True
        )
        btn_ogrenciler.bind(on_press=self.open_ogrenciler_listesi)
        self.main_layout.add_widget(btn_ogrenciler)
    
        # YENİ BUTON: Ayrılan
        btn_ayrilan = RoundedButton(
            text='Ayrılan\nBorç Biten',
            size_hint=(0.30, 0.1),
            pos_hint={'x': 0.35, 'y': 0.35},
            background_color=self.warning_color,
            color=self.text_light,
            halign='center',
            font_size=button_font_size,
            bold=True
        )
        btn_ayrilan.bind(on_press=self.open_ayrilan_listesi)
        self.main_layout.add_widget(btn_ayrilan)
    
        # === YENİ BUTON: MOD ===
        btn_mod = RoundedButton(
            text='Mod\nBaşlama',
            size_hint=(0.30, 0.1),
            pos_hint={'x': 0.65, 'y': 0.35},
            background_color=self.primary_color,
            color=self.text_light,
            halign='center',
            font_size=button_font_size,
            bold=True
        )
        btn_mod.bind(on_press=self.open_mod_listesi)
        self.main_layout.add_widget(btn_mod)
        # === YENİ BUTON: FOTO ===
        btn_foto = RoundedButton(
            text='FOTO',
            size_hint=(0.9, 0.08),
            pos_hint={'x': 0.05, 'y': 0.12},
            background_color=self.accent_color,
            color=self.text_light,
            font_size=button_font_size,
            bold=True
        )
        btn_foto.bind(on_press=self.open_foto_galeri)
        self.main_layout.add_widget(btn_foto)
        # === YENİ BUTON SONU ===
        # === YENİ BUTON SONU ===
    
        btn_cikis = RoundedButton(
            text='ÇIKIŞ',
            size_hint=(0.9, 0.08),
            pos_hint={'x': 0.05, 'y': 0.02},
            background_color=self.danger_color,
            color=self.text_light,
            font_size=button_font_size,
            bold=True
        )
        
        # Kısa basma ve uzun basma değişkenleri
        self._cikis_press_timer = [None]
        self._cikis_long_fired = [False]
        
        def _start_long_press_timer(instance):
            self._cikis_long_fired[0] = False
            self._cikis_press_timer[0] = Clock.schedule_once(lambda dt: _trigger_long_press_cikis(instance), 1.0)
        
        def _cancel_long_press_timer(instance):
            if self._cikis_press_timer[0] is not None:
                self._cikis_press_timer[0].cancel()
                self._cikis_press_timer[0] = None
            if not self._cikis_long_fired[0]:
                # Kısa basma: exit popup göster
                self.show_exit_popup()
        
        def _trigger_long_press_cikis(instance):
            """Uzun basınca exec() ile ZDmenu.py çalıştır"""
            self._cikis_long_fired[0] = True
            self._cikis_press_timer[0] = None
            try:
                os.chdir('/storage/emulated/0/ZDdrive/ZDMenu/')
                # Ekranı temizle ama Kivy döngüsünü durdurma
                if hasattr(self, 'root') and self.root:
                    self.root.clear_widgets()
                if hasattr(self, 'main_layout') and self.main_layout:
                    self.main_layout.clear_widgets()
                new_globals = {'__name__': '__main__', '__file__': '/storage/emulated/0/ZDdrive/ZDMenu/ZDmenu.py'}
                new_globals.update(globals())
                with open('/storage/emulated/0/ZDdrive/ZDMenu/ZDmenu.py', 'r', encoding='utf-8') as f:
                    exec(f.read(), new_globals)
            except Exception as e:
                popup = Popup(title='Hata', content=Label(text=f"ZDmenu.py çalıştırılamadı:\n{str(e)}"), size_hint=(0.8, 0.4))
                popup.open()
        
        btn_cikis.bind(on_press=_start_long_press_timer, on_release=_cancel_long_press_timer)
        self.main_layout.add_widget(btn_cikis)

    def build(self):
        varsayilan_ayarlar = {"backup_path": "backup"}
        if os.path.exists("ayarlar.json"):
            try:
                with open("ayarlar.json", "r") as f:
                    varsayilan_ayarlar = json.load(f)
            except:
                pass
        backup_path = varsayilan_ayarlar.get("backup_path", "backup")
        os.makedirs(backup_path, exist_ok=True)
        self.data_file = os.path.join(backup_path, 'ZDhesapYDK.json')
        self.backup_path = backup_path
        self.ayarlari_ = varsayilan_ayarlar
        self.main_layout = FloatLayout()
        Window.bind(on_keyboard=self.on_back_button)
        self.header_bg_color = get_color_from_hex('#3498DB')
        self.header_text_color = get_color_from_hex('#FFFFFF')
        self.primary_color = get_color_from_hex('#2980B9')
        self.secondary_color = get_color_from_hex('#3498DB')
        self.accent_color = get_color_from_hex('#1ABC9C')
        self.text_light = get_color_from_hex('#FFFFFF')
        self.text_dark = get_color_from_hex('#2C3E50')
        self.danger_color = get_color_from_hex('#E74C3C')
        self.success_color = get_color_from_hex('#27AE60')
        self.warning_color = get_color_from_hex('#F39C12')
        # VERİ ÖNBELLEĞİ
        self._cache_data = None
        self.load_data_to_cache()
        self.otomatik_yedekleme_kontrol_et()
        bugun = datetime.datetime.now()
        self.secili_ay = bugun.month
        self.secili_yil = bugun.year % 100
        self.ay_isimleri = ["Ocak", "Şubat", "Mart", "Nisan", "Mayıs", "Haziran", "Temmuz", "Ağustos", "Eylül", "Ekim", "Kasım", "Aralık"]
        self.mod_kisi_listesi = []
        self.create_main_screen()
        return self.main_layout
    
    def load_data_to_cache(self):
        if os.path.exists(self.data_file):
            try:
                with open(self.data_file, 'r', encoding='utf-8') as f:
                    self._cache_data = json.load(f)
                    if not isinstance(self._cache_data, list):
                        self._cache_data = []
            except:
                self._cache_data = []
        else:
            self._cache_data = []
    
    def refresh_cache(self):
        self.load_data_to_cache()
 
    def open_kisi_ekle(self, instance):
        self.main_layout.clear_widgets()
        self.create_kisi_ekle_screen()
    def create_kisi_ekle_screen(self):
        layout = FloatLayout()
        
        title_label = Label(
            text='KİŞİ EKLE',
            size_hint=(0.8, 0.08),
            pos_hint={'x': 0.1, 'top': 0.98},
            color=self.text_dark,
            bold=True,
            font_size='20sp',
            halign='center'
        )
        layout.add_widget(title_label)
        
        # Ad Soyad
        ad_soyad_label = Label(
            text='Ad Soyad:',
            size_hint=(0.2, 0.06),
            pos_hint={'x': 0.06, 'y': 0.85},
            color=self.text_dark,
            halign='right',
            font_size='16sp',
        )
        layout.add_widget(ad_soyad_label)
        self.ad_soyad_input = TextInput(
            multiline=False,
            size_hint=(0.65, 0.06),
            pos_hint={'x': 0.30, 'y': 0.85},
            hint_text='Ad Soyad Gir',
            font_size='16sp',
            halign='center',
            padding=[10, 26, 10, 10]
        )
        layout.add_widget(self.ad_soyad_input)
        
        # Sınıf
        sinif_label = Label(
            text='Sınıf:',
            size_hint=(0.15, 0.06),
            pos_hint={'x': 0.06, 'y': 0.75},
            color=self.text_dark,
            halign='right',
            font_size='16sp'
        )
        layout.add_widget(sinif_label)
        self.sinif_spinner = RoundedSpinner(
            text='5',
            values=['5', '6', '7', '8', '9', '10', '11', '12', 'M1', 'M2', 'M3', 'M4', 'MT', 'G1', 'G2', 'G3', 'GT'],
            size_hint=(0.2, 0.06),
            pos_hint={'x': 0.25, 'y': 0.75},
            font_size='16sp'
        )
        layout.add_widget(self.sinif_spinner)
        
        # Grup
        grup_label = Label(
            text='Grup:',
            size_hint=(0.15, 0.06),
            pos_hint={'x': 0.50, 'y': 0.75},
            color=self.text_dark,
            halign='right',
            font_size='16sp'
        )
        layout.add_widget(grup_label)
        self.grup_spinner = RoundedSpinner(
            text='1',
            values=['1', '2', '3', '4', '5', '6'],
            size_hint=(0.2, 0.06),
            pos_hint={'x': 0.65, 'y': 0.75},
            font_size='16sp'
        )
        layout.add_widget(self.grup_spinner)
        
        # Mod
        mod_label = Label(
            text='Mod:',
            size_hint=(0.20, 0.06),
            pos_hint={'x': 0.06, 'y': 0.65},
            color=self.text_dark,
            halign='right',
            font_size='16sp'
        )
        layout.add_widget(mod_label)
        self.mod_spinner = RoundedSpinner(
            text='standart',
            values=['standart', 'performans', 'elite', 'tüm koç'],
            size_hint=(0.28, 0.06),
            pos_hint={'x': 0.25, 'y': 0.65},
            font_size='14sp'
        )
        self.mod_spinner.bind(text=self.update_ucret_from_sinif)
        layout.add_widget(self.mod_spinner)
        
        # Başlama
        baslama_label = Label(
            text='Başlama:',
            size_hint=(0.12, 0.06),
            pos_hint={'x': 0.60, 'y': 0.65},
            color=self.text_dark,
            halign='right',
            font_size='16sp'
        )
        layout.add_widget(baslama_label)
        self.baslama_spinner = RoundedSpinner(
            text='N',
            values=['6', '7', 'N'],
            size_hint=(0.15, 0.06),
            pos_hint={'x': 0.8, 'y': 0.65},
            font_size='14sp'
        )
        self.baslama_spinner.bind(text=self.update_ucret_from_sinif)
        layout.add_widget(self.baslama_spinner)
        
        # Ücret
        ucret_label = Label(
            text='Ücret:',
            size_hint=(0.2, 0.06),
            pos_hint={'x': 0.06, 'y': 0.55},
            color=self.text_dark,
            font_size='16sp'
        )
        layout.add_widget(ucret_label)
        self.ucret_input = TextInput(
            multiline=False,
            input_type='number',
            size_hint=(0.5, 0.06),
            pos_hint={'x': 0.30, 'y': 0.55},
            hint_text='0',
            font_size='16sp',
            halign='center',
            padding=[10, 26, 10, 10]
        )
        layout.add_widget(self.ucret_input)
        
        # Peşinat
        pesinat_label = Label(
            text='Peşinat:\nGün/Ay/Yıl',
            size_hint=(0.2, 0.06),
            halign='center',
            pos_hint={'x': 0.07, 'y': 0.45},
            color=self.text_dark,
            font_size='16sp'
        )
        layout.add_widget(pesinat_label)
        self.pesinat_gun_spinner = RoundedSpinner(
            text='15',
            values=[str(i) for i in range(1, 32)],
            size_hint=(0.10, 0.06),
            pos_hint={'x': 0.30, 'y': 0.45},
            font_size='16sp'
        )
        layout.add_widget(self.pesinat_gun_spinner)
        self.pesinat_ay_spinner = RoundedSpinner(
            text='8',
            values=[str(i) for i in range(1, 13)],
            size_hint=(0.10, 0.06),
            pos_hint={'x': 0.42, 'y': 0.45},
            font_size='16sp'
        )
        layout.add_widget(self.pesinat_ay_spinner)
        self.pesinat_yil_spinner = RoundedSpinner(
            text='26',
            values=[str(i) for i in range(25, 33)],
            size_hint=(0.10, 0.06),
            pos_hint={'x': 0.54, 'y': 0.45},
            font_size='16sp'
        )
        layout.add_widget(self.pesinat_yil_spinner)
        self.pesinat_tutar_input = TextInput(
            multiline=False,
            input_type='number',
            size_hint=(0.30, 0.06),
            pos_hint={'x': 0.66, 'y': 0.45},
            hint_text='0',
            font_size='16sp',
            halign='center',
            padding=[10, 26, 10, 10]
        )
        layout.add_widget(self.pesinat_tutar_input)
        
        # Taksit
        taksit_label = Label(
            text='Taksit:\nG/A/Y/A/Y',
            size_hint=(0.2, 0.06),
            halign='center',
            pos_hint={'x': 0.06, 'y': 0.35},
            color=self.text_dark,
            font_size='16sp'
        )
        layout.add_widget(taksit_label)
        self.taksit_gun_spinner = RoundedSpinner(
            text='15',
            values=[str(i) for i in range(1, 32)],
            size_hint=(0.10, 0.06),
            pos_hint={'x': 0.30, 'y': 0.35},
            font_size='16sp'
        )
        layout.add_widget(self.taksit_gun_spinner)
        
        baslangic_ay_yil_label = Label(
            text='Bş',
            size_hint=(0.06, 0.06),
            pos_hint={'x': 0.40, 'y': 0.35},
            color=self.text_dark,
            font_size='14sp'
        )
        layout.add_widget(baslangic_ay_yil_label)
        self.taksit_baslangic_ay_spinner = RoundedSpinner(
            text='8',
            values=[str(i) for i in range(1, 13)],
            size_hint=(0.1, 0.06),
            pos_hint={'x': 0.47, 'y': 0.35},
            font_size='14sp'
        )
        layout.add_widget(self.taksit_baslangic_ay_spinner)
        self.taksit_baslangic_yil_spinner = RoundedSpinner(
            text='26',
            values=[str(i) for i in range(25, 33)],
            size_hint=(0.1, 0.06),
            pos_hint={'x': 0.59, 'y': 0.35},
            font_size='14sp'
        )
        layout.add_widget(self.taksit_baslangic_yil_spinner)
        
        bitis_ay_yil_label = Label(
            text='Bt',
            size_hint=(0.06, 0.06),
            pos_hint={'x': 0.70, 'y': 0.35},
            color=self.text_dark,
            font_size='14sp'
        )
        layout.add_widget(bitis_ay_yil_label)
        self.taksit_bitis_ay_spinner = RoundedSpinner(
            text='5',
            values=[str(i) for i in range(1, 13)],
            size_hint=(0.1, 0.06),
            pos_hint={'x': 0.76, 'y': 0.35},
            font_size='14sp'
        )
        layout.add_widget(self.taksit_bitis_ay_spinner)
        self.taksit_bitis_yil_spinner = RoundedSpinner(
            text='26',
            values=[str(i) for i in range(25, 33)],
            size_hint=(0.1, 0.06),
            pos_hint={'x': 0.88, 'y': 0.35},
            font_size='14sp'
        )
        layout.add_widget(self.taksit_bitis_yil_spinner)
        
        # Hesaplanan Tutar
        hesaplanan_label = Label(
            text='Hesaplanan\nTutar:',
            size_hint=(0.2, 0.06),
            halign='center',
            pos_hint={'x': 0.1, 'y': 0.25},
            color=(0.9, 0.6, 0.3, 1),
            font_size='16sp',
        )
        layout.add_widget(hesaplanan_label)
        self.hesaplanan_tutar_label = Label(
            text='0',
            size_hint=(0.6, 0.06),
            pos_hint={'x': 0.35, 'y': 0.25},
            color=self.accent_color,
            font_size='20sp',
            halign='center',
            padding=[10, 26, 10, 10]
        )
        layout.add_widget(self.hesaplanan_tutar_label)
              
        # İndirim
        indirim_label = Label(
            text='İndirim:',
            size_hint=(0.2, 0.06),
            pos_hint={'x': 0.1, 'y': 0.18},
            color=self.text_dark,
            font_size='16sp'
        )
        layout.add_widget(indirim_label)
        self.indirim_input = TextInput(
            multiline=False,
            input_type='number',
            size_hint=(0.6, 0.06),
            pos_hint={'x': 0.35, 'y': 0.18},
            hint_text='0',
            font_size='16sp',
            halign='center',
            padding=[10, 26, 10, 10]
        )
        layout.add_widget(self.indirim_input)

        # Taksitleme Tutarı
        taksitleme_tutari_label = Label(
            text='Taksitleme\nTutarı:',
            size_hint=(0.2, 0.06),
            halign='center',
            pos_hint={'x': 0.1, 'y': 0.1},
            color=(0.9, 0.6, 0.3, 1),
            font_size='16sp',
        )
        layout.add_widget(taksitleme_tutari_label)
        self.taksitleme_tutari_input = TextInput(
            multiline=False,
            input_type='number',
            size_hint=(0.6, 0.06),
            pos_hint={'x': 0.35, 'y': 0.1},
            hint_text='0',
            font_size='20sp',
            halign='center',
            padding=[10, 26, 10, 10]
        )
        layout.add_widget(self.taksitleme_tutari_input)
        
        # Butonlar
        btn_taksitle = RoundedButton(
            text='TAKSİTLE',
            size_hint=(0.27, 0.07),
            pos_hint={'x': 0.05, 'y': 0.01},
            background_color=self.success_color,
            color=self.text_light,
            font_size='16sp',
            bold=True
        )
        btn_taksitle.bind(on_press=self.open_taksitle)
        layout.add_widget(btn_taksitle)
        
        btn_geri = RoundedButton(
            text='GERİ',
            size_hint=(0.3, 0.07),
            pos_hint={'right': 0.95, 'y': 0.01},
            background_color=self.danger_color,
            color=self.text_light,
            font_size='16sp',
            bold=True
        )
        btn_geri.bind(on_press=self.go_back)
        layout.add_widget(btn_geri)
        
        self.main_layout.add_widget(layout)
        
        # Bindings
        self.ucret_input.bind(text=self.update_hesaplanan_tutar)
        self.indirim_input.bind(text=self.update_hesaplanan_tutar)
        self.pesinat_tutar_input.bind(text=self.update_hesaplanan_tutar)
        self.taksit_baslangic_ay_spinner.bind(text=self.update_hesaplanan_tutar)
        self.taksit_baslangic_yil_spinner.bind(text=self.update_hesaplanan_tutar)
        self.taksit_bitis_ay_spinner.bind(text=self.update_hesaplanan_tutar)
        self.taksit_bitis_yil_spinner.bind(text=self.update_hesaplanan_tutar)
        
        Clock.schedule_once(lambda dt: self.update_ucret_from_sinif(None, None), 0.1)
        self.update_hesaplanan_tutar()

    def update_ucret_from_sinif(self, instance, value):
        """Mod ve Başlama seçimlerine göre ücreti otomatik doldurur."""
        if not os.path.exists(self.data_file):
            return
        try:
            with open(self.data_file, 'r', encoding='utf-8') as f:
                data = json.load(f)
            ucret_verisi = None
            for item in reversed(data):
                if item.get('ad_soyad') == 'ÜCRET_VERISI':
                    ucret_verisi = item
                    break
            if ucret_verisi:
                mod = self.mod_spinner.text if hasattr(self, 'mod_spinner') else 'standart'
                baslama = self.baslama_spinner.text if hasattr(self, 'baslama_spinner') else 'N'
                
                mod_key = {
                    'standart': 'standart',
                    'performans': 'performans',
                    'elite': 'elite',
                    'tüm koç': 'tumkoc'
                }.get(mod, 'standart')
                
                baslama_key = {
                    '6': '6ay',
                    '7': '7ay',
                    'N': 'normal'
                }.get(baslama, 'normal')
                
                ucret_key = f'info_{mod_key}_{baslama_key}'
                ucret_degeri = ucret_verisi.get(ucret_key, 0)
                
                self.ucret_input.text = str(int(float(ucret_degeri)))
                
                # === EKLENEN SATIR ===
                self.update_hesaplanan_tutar()
                
        except Exception as e:
            print(f"Ücret yükleme hatası: {e}")
         
    def update_hesaplanan_tutar(self, *args):
        try:
            ucret = max(0, float(self.ucret_input.text or 0))
            indirim = max(0, float(self.indirim_input.text or 0))
            pesinat = max(0, float(self.pesinat_tutar_input.text or 0))
            bas_ay = int(self.taksit_baslangic_ay_spinner.text)
            bas_yil = int(self.taksit_baslangic_yil_spinner.text)
            bit_ay = int(self.taksit_bitis_ay_spinner.text)
            bit_yil = int(self.taksit_bitis_yil_spinner.text)
            # Ay sayısını hesapla
            if bas_yil == bit_yil:
                if bit_ay >= bas_ay:
                    ay_sayisi = bit_ay - bas_ay + 1
                else:
                    ay_sayisi = (12 - bas_ay + 1) + bit_ay
            else:
                ay_sayisi = (12 - bas_ay + 1) + bit_ay + (bit_yil - bas_yil - 1) * 12
            if ay_sayisi <= 0:
                ay_sayisi = 1
            # TOPLAM BORÇ = (ücret * ay_sayisi) - peşinat
            toplam_borc = (ucret * ay_sayisi) - pesinat
            if toplam_borc < 0:
                toplam_borc = 0
            # HESAPLANAN TUTAR = toplam_borç / ay_sayısı
            hesaplanan = toplam_borc / ay_sayisi
            if hesaplanan < 0:
                hesaplanan = 0
            # TAKSİTLEME TUTARI = hesaplanan - indirim
            taksitleme = hesaplanan - indirim
            if taksitleme < 0:
                taksitleme = 0
            self.hesaplanan_tutar_label.text = str(int(hesaplanan))
            self.taksitleme_tutari_input.text = str(int(taksitleme))
        except Exception as e:
            self.hesaplanan_tutar_label.text = '0'
            self.taksitleme_tutari_input.text = '0'
          
    def create_upper_info_grid(self, layout):
        """Ad Soyad, Sınıf, Grup, Mod, Başlama için düzenli grid oluşturur."""
        from kivy.uix.gridlayout import GridLayout
        
        ust_grid = GridLayout(
            cols=4, 
            size_hint=(0.95, None), 
            height=250, 
            pos_hint={'x': 0.025, 'y': 0.70}, 
            spacing=10, 
            row_force_default=True, 
            row_default_height=50
        )
        
        # Ad Soyad
        ust_grid.add_widget(Label(text='Ad Soyad:', color=self.text_dark, size_hint_x=0.2, halign='right'))
        self.ad_soyad_input = TextInput(multiline=False, hint_text='Ad Soyad Gir', font_size='16sp', size_hint_x=0.3)
        ust_grid.add_widget(self.ad_soyad_input)
        
        # Sınıf
        ust_grid.add_widget(Label(text='Sınıf:', color=self.text_dark, size_hint_x=0.15, halign='right'))
        self.sinif_spinner = RoundedSpinner(text='9', values=['5','6','7','8','9','10','11','12','M1','M2','M3','M4','MT','G1','G2','G3','GT'], font_size='16sp', size_hint_x=0.2)
        ust_grid.add_widget(self.sinif_spinner)
        
        # Grup
        ust_grid.add_widget(Label(text='Grup:', color=self.text_dark, size_hint_x=0.2, halign='right'))
        self.grup_spinner = RoundedSpinner(text='1', values=['1','2','3','4','5','6'], font_size='16sp', size_hint_x=0.3)
        ust_grid.add_widget(self.grup_spinner)
        
        # Mod
        ust_grid.add_widget(Label(text='Mod:', color=self.text_dark, size_hint_x=0.15, halign='right'))
        self.mod_spinner = RoundedSpinner(text='performans', values=['standart','performans','elite','tüm koç'], font_size='14sp', size_hint_x=0.2)
        self.mod_spinner.bind(text=self.update_ucret_from_sinif)
        ust_grid.add_widget(self.mod_spinner)
        
        # Başlama
        ust_grid.add_widget(Label(text='Başlama:', color=self.text_dark, size_hint_x=0.2, halign='right'))
        self.baslama_spinner = RoundedSpinner(text='7', values=['6','7','N'], font_size='14sp', size_hint_x=0.3)
        self.baslama_spinner.bind(text=self.update_ucret_from_sinif)
        ust_grid.add_widget(self.baslama_spinner)
        
        layout.add_widget(ust_grid)

    def open_taksitle(self, instance):
        self.save_kisi_data_for_edit()
        self.main_layout.clear_widgets()
        self.create_taksitle_screen()

    def create_taksitle_screen(self):
        layout = FloatLayout()
        title_label = Label(text='TAKSİTLER', size_hint=(0.1, 0.08), pos_hint={'x': 0.11, 'y': 0.93}, color=self.text_dark, bold=True, font_size='16sp', halign='center')
        layout.add_widget(title_label)
        current_date = datetime.datetime.now().strftime("%d/%m/%Y")
        date_label = Label(text=f'Bugün: {current_date}', size_hint=(0.7, 0.08), pos_hint={'x': 0.20, 'y': 0.93}, color=self.text_dark, font_size='16sp', halign='left')
        layout.add_widget(date_label)
        mod_baslama_label = Label(text=f'Mod: {self.mod_spinner.text} | Başlama: {self.baslama_spinner.text}', size_hint=(0.92, 0.05), pos_hint={'x': 0.1, 'y': 0.87}, color=self.accent_color, halign='center', font_size='14sp', bold=True)
        layout.add_widget(mod_baslama_label)
        ad_soyad_label = Label(text=f'Ögrenci:  {self.ad_soyad_input.text}', size_hint=(0.92, 0.06), pos_hint={'x': 0.1, 'y': 0.83}, color=self.text_dark, halign='center', font_size='16sp')
        layout.add_widget(ad_soyad_label)
        sinif_grup_label = Label(text=f'Sınıf: {self.sinif_spinner.text} | Grup: {self.grup_spinner.text}', size_hint=(1, 0.08), pos_hint={'x': 0.1, 'y': 0.77}, color=self.text_dark, halign='center', font_size='16sp')
        layout.add_widget(sinif_grup_label)
        headers = ['Tarih', 'İzah', 'Ödenen', 'Ö.cek', 'Kalan']
        x_positions = [0.05, 0.23, 0.45, 0.61, 0.77]
        widths = [0.18, 0.22, 0.16, 0.16, 0.18]
        for i, header in enumerate(headers):
            label = Label(text=header, size_hint=(widths[i], 0.05), pos_hint={'x': x_positions[i], 'y': 0.73}, color=self.text_dark, font_size='14sp', bold=True, halign='center')
            layout.add_widget(label)
        scroll_view = ScrollView(size_hint=(1, 0.60), pos_hint={'x': 0, 'y': 0.13})
        content_layout = BoxLayout(orientation='vertical', size_hint_y=None, spacing=15, padding=[0, 20, 0, 20])
        content_layout.bind(minimum_height=content_layout.setter('height'))
        scroll_view.add_widget(content_layout)
        layout.add_widget(scroll_view)
        # PEŞİNAT SATIRI
        pesinat_tarih = f"{self.pesinat_gun_spinner.text}.{self.pesinat_ay_spinner.text}.{self.pesinat_yil_spinner.text}"
        pesinat_aciklama = "peşinat"
        pesinat_odenen = "0"
        pesinat_odenecek = self.pesinat_tutar_input.text or "0"
        pesinat_kalan = pesinat_odenecek
        pesinat_row = FloatLayout(size_hint_y=None, height=65)
        self.create_row(pesinat_row, pesinat_tarih, pesinat_aciklama, pesinat_odenen, pesinat_odenecek, pesinat_kalan, 0, is_pesinat=True)
        ayirac_ekle(pesinat_row)
        content_layout.add_widget(pesinat_row)
        # TAKSİTLER - DÜZELTİLMİŞ HESAPLAMA
        try:
            baslangic_ay = int(self.taksit_baslangic_ay_spinner.text)
            baslangic_yil = int(self.taksit_baslangic_yil_spinner.text)
            bitis_ay = int(self.taksit_bitis_ay_spinner.text)
            bitis_yil = int(self.taksit_bitis_yil_spinner.text)
            taksit_tutari = float(self.taksitleme_tutari_input.text or 0)
            if taksit_tutari == 0:
                taksit_tutari = float(self.hesaplanan_tutar_label.text or 0)
            # DÜZELTİLMİŞ TAKSİT SAYISI HESABI
            if baslangic_yil == bitis_yil:
                taksit_sayisi = bitis_ay - baslangic_ay + 1
                if taksit_sayisi < 0:
                    taksit_sayisi = 0
            else:
                yil_farki = bitis_yil - baslangic_yil
                if yil_farki == 1:
                    taksit_sayisi = (12 - baslangic_ay + 1) + bitis_ay
                else:
                    taksit_sayisi = (12 - baslangic_ay + 1) + bitis_ay + ((yil_farki - 1) * 12)
            if taksit_sayisi <= 0:
                hata = Popup(title='Hata', content=Label(text='Taksit bitiş tarihi başlangıçtan önce olamaz!'), size_hint=(0.7, 0.3))
                hata.open()
                return
        except Exception as e:
            taksit_tutari = 0
            taksit_sayisi = 0
        current_ay = baslangic_ay
        current_yil = baslangic_yil
        for i in range(taksit_sayisi):
            tarih = f"{self.taksit_gun_spinner.text}.{current_ay}.{current_yil}"
            aciklama = f"taksit {i+1}"
            odenen = "0"
            odenecek = str(int(taksit_tutari))
            kalan = odenecek
            taksit_row = FloatLayout(size_hint_y=None, height=65)
            self.create_row(taksit_row, tarih, aciklama, odenen, odenecek, kalan, 0, taksit_index=i+1)
            ayirac_ekle(taksit_row)
            content_layout.add_widget(taksit_row)
            current_ay += 1
            if current_ay > 12:
                current_ay = 1
                current_yil += 1
        # TÜMÜNÜ KAYDET BUTONU
        btn_kaydet_foto = RoundedButton(text='TÜMÜNÜ\nKAYDET', size_hint=(0.20, 0.08), pos_hint={'right': 0.98, 'top': 0.99}, background_color=self.success_color, color=self.text_light, font_size='12sp', bold=True, halign='center')
        def save_with_temp_kisi(instance):
            old_kisi = getattr(self, 'secilen_kisi', None)
            self.secilen_kisi = None
            try:
                toplam_pesinat = float(self.pesinat_tutar_input.text or 0)
                taksit_tutari = float(self.taksitleme_tutari_input.text or 0)
                if taksit_tutari == 0:
                    taksit_tutari = float(self.hesaplanan_tutar_label.text or 0)
                bas_ay = int(self.taksit_baslangic_ay_spinner.text)
                bas_yil = int(self.taksit_baslangic_yil_spinner.text)
                bit_ay = int(self.taksit_bitis_ay_spinner.text)
                bit_yil = int(self.taksit_bitis_yil_spinner.text)
                # AYNI HESAPLAMA BURADA DA YAPILMALI
                if bas_yil == bit_yil:
                    t_sayisi = bit_ay - bas_ay + 1
                    if t_sayisi < 0:
                        t_sayisi = 0
                else:
                    yil_farki = bit_yil - bas_yil
                    if yil_farki == 1:
                        t_sayisi = (12 - bas_ay + 1) + bit_ay
                    else:
                        t_sayisi = (12 - bas_ay + 1) + bit_ay + ((yil_farki - 1) * 12)
                toplam_taksit = taksit_tutari * t_sayisi
                toplam_odenecek = toplam_pesinat + toplam_taksit
                toplam_odenen = 0
                toplam_kalan = toplam_odenecek
            except:
                toplam_odenen = toplam_odenecek = toplam_kalan = 0
            self.capture_scroll_content(content_layout, title_label.text, t_odenen=toplam_odenen, t_odenecek=toplam_odenecek, t_kalan=toplam_kalan)
            self.secilen_kisi = old_kisi
        btn_kaydet_foto.bind(on_press=save_with_temp_kisi)
        layout.add_widget(btn_kaydet_foto)
        # ALT TOPLAM ETİKETLERİ
        try:
            toplam_pesinat = float(self.pesinat_tutar_input.text or 0)
            toplam_taksit = taksit_tutari * taksit_sayisi
            toplam_odenen = 0
            toplam_odenecek = toplam_pesinat + toplam_taksit
        except:
            toplam_odenen = toplam_odenecek = 0
        toplam_label = Label(text='TOPLAM', size_hint=(0.18, 0.05), pos_hint={'x': 0.05, 'y': 0.08}, color=self.text_dark, font_size='16sp', bold=True, halign='left')
        layout.add_widget(toplam_label)
        toplam_odenen_label = Label(text=str(int(toplam_odenen)), size_hint=(0.16, 0.05), pos_hint={'x': 0.45, 'y': 0.08}, color=self.success_color, font_size='16sp', bold=True, halign='center')
        layout.add_widget(toplam_odenen_label)
        toplam_odenecek_label = Label(text=str(int(toplam_odenecek)), size_hint=(0.16, 0.05), pos_hint={'x': 0.61, 'y': 0.08}, color=self.danger_color, font_size='16sp', bold=True, halign='center')
        layout.add_widget(toplam_odenecek_label)
        toplam_kalan_label = Label(text=str(int(toplam_odenecek)), size_hint=(0.18, 0.05), pos_hint={'x': 0.77, 'y': 0.08}, color=self.warning_color, font_size='16sp', bold=True, halign='center')
        layout.add_widget(toplam_kalan_label)
        # ALT BUTONLAR
        btn_kaydet = RoundedButton(text='KAYDET', size_hint=(0.27, 0.07), pos_hint={'x': 0.05, 'y': 0.01}, background_color=self.danger_color, color=self.text_light, font_size='16sp', bold=True)
        btn_kaydet.bind(on_press=self.save_taksit_data)
        layout.add_widget(btn_kaydet)
        btn_duzelt = RoundedButton(text='DÜZELT', size_hint=(0.27, 0.07), pos_hint={'x': 0.37, 'y': 0.01}, background_color=self.warning_color, color=self.text_light, font_size='16sp', bold=True)
        btn_duzelt.bind(on_press=self.go_back_to_kisi_ekle_with_data)
        layout.add_widget(btn_duzelt)
        btn_geri = RoundedButton(text='GERİ', size_hint=(0.26, 0.07), pos_hint={'x': 0.69, 'y': 0.01}, background_color=self.danger_color, color=self.text_light, font_size='16sp', bold=True)
        btn_geri.bind(on_press=self.go_back_to_kisi_ekle_with_data)
        layout.add_widget(btn_geri)
        self.main_layout.add_widget(layout)

    def create_row(self, layout, tarih, aciklama, odenen, odenecek, kalan, y_pos, taksit_index=None, is_pesinat=False):
        y_val = y_pos if y_pos != 0 else 0
        tarih_label = Label(
            text=tarih,
            size_hint=(0.18, 1 if y_pos == 0 else 0.05),
            pos_hint={'x': 0.05, 'y': y_val},
            color=self.text_dark,
            font_size='18sp',
            halign='center'
        )
        layout.add_widget(tarih_label)
    
        aciklama_label = Label(
            text=aciklama,
            size_hint=(0.22, 1 if y_pos == 0 else 0.05),
            pos_hint={'x': 0.23, 'y': y_val},
            color=self.text_dark,
            font_size='18sp',
            halign='center'
        )
        layout.add_widget(aciklama_label)
    
        odenen_label = Label(
            text=odenen,
            size_hint=(0.16, 1 if y_pos == 0 else 0.05),
            pos_hint={'x': 0.45, 'y': y_val},
            color=self.success_color,
            font_size='18sp',
            halign='center'
        )
        layout.add_widget(odenen_label)
    
        odenecek_label = Label(
            text=odenecek,
            size_hint=(0.16, 1 if y_pos == 0 else 0.05),
            pos_hint={'x': 0.61, 'y': y_val},
            color=self.danger_color,
            font_size='18sp',
            halign='center'
        )
        layout.add_widget(odenecek_label)
    
        kalan_label = Label(
            text=kalan,
            size_hint=(0.18, 1 if y_pos == 0 else 0.05),
            pos_hint={'x': 0.77, 'y': y_val},
            color=self.warning_color,
            font_size='18sp',
            bold=True,
            halign='center'
        )
        layout.add_widget(kalan_label)

    def save_taksit_data(self, instance):
        if os.path.exists(self.data_file):
            try:
                with open(self.data_file, 'r', encoding='utf-8') as f:
                    data_list = json.load(f)
                    if not isinstance(data_list, list):
                        data_list = []
            except:
                data_list = []
        else:
            data_list = []
        odeme_durumu_listesi = []
        pesinat_tarih = f"{self.pesinat_gun_spinner.text}.{self.pesinat_ay_spinner.text}.{self.pesinat_yil_spinner.text}"
        pesinat_id = datetime.datetime.now().strftime("%Y%m%d%H%M%S%f") + "_pesinat"
        odeme_durumu_listesi.append({
            "id": pesinat_id,
            "tarih": pesinat_tarih,
            "aciklama": "peşinat",
            "odenen": 0,
            "tip": "ana",
            "orijinal_tutar": int(float(self.pesinat_tutar_input.text or 0)),
            "tarih_kaydi": datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        })
        baslangic_ay = int(self.taksit_baslangic_ay_spinner.text)
        baslangic_yil = int(self.taksit_baslangic_yil_spinner.text)
        bitis_ay = int(self.taksit_bitis_ay_spinner.text)
        bitis_yil = int(self.taksit_bitis_yil_spinner.text)
        taksit_gun = int(self.taksit_gun_spinner.text)
        current_ay = baslangic_ay
        current_yil = baslangic_yil
        # DÜZELTİLMİŞ TAKSİT SAYISI HESABI
        if baslangic_yil == bitis_yil:
            taksit_sayisi = bitis_ay - baslangic_ay + 1
            if taksit_sayisi < 0:
                taksit_sayisi = 0
        else:
            yil_farki = bitis_yil - baslangic_yil
            if yil_farki == 1:
                taksit_sayisi = (12 - baslangic_ay + 1) + bitis_ay
            else:
                taksit_sayisi = (12 - baslangic_ay + 1) + bitis_ay + ((yil_farki - 1) * 12)
        if taksit_sayisi <= 0:
            hata = Popup(title='Hata', content=Label(text='Taksit bitiş tarihi başlangıçtan önce olamaz!'), size_hint=(0.7, 0.3))
            hata.open()
            return
        for i in range(taksit_sayisi):
            tarih = f"{taksit_gun}.{current_ay}.{current_yil}"
            aciklama = f"taksit {i+1}"
            taksit_id = datetime.datetime.now().strftime("%Y%m%d%H%M%S%f") + f"_taksit{i+1}"
            _taksit_tutar_raw = int(float(self.taksitleme_tutari_input.text or 0))
            if _taksit_tutar_raw == 0:
                _taksit_tutar_raw = int(float(self.hesaplanan_tutar_label.text or 0))
            odeme_durumu_listesi.append({
                "id": taksit_id,
                "tarih": tarih,
                "aciklama": aciklama,
                "odenen": 0,
                "tip": "ana",
                "orijinal_tutar": _taksit_tutar_raw,
                "tarih_kaydi": datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            })
            current_ay += 1
            if current_ay > 12:
                current_ay = 1
                current_yil += 1
        # AYNI KİŞİ KONTROLÜ
        for existing in data_list:
            if (existing.get('ad_soyad') == self.ad_soyad_input.text and 
                existing.get('sinif') == self.sinif_spinner.text and 
                existing.get('grup') == self.grup_spinner.text):
                hata = Popup(title='Hata', content=Label(text='Bu kişi zaten kayıtlı!'), size_hint=(0.6, 0.3))
                hata.open()
                return
        new_person = {
            'ad_soyad': self.ad_soyad_input.text,
            'sinif': self.sinif_spinner.text,
            'grup': self.grup_spinner.text,
            'mod': self.mod_spinner.text,
            'baslama': self.baslama_spinner.text,
            'ucret': int(float(self.ucret_input.text or 0)),
            'indirim': int(float(self.indirim_input.text or 0)),
            'pesinat_gun': int(self.pesinat_gun_spinner.text),
            'pesinat_ay': int(self.pesinat_ay_spinner.text),
            'pesinat_yil': int(self.pesinat_yil_spinner.text),
            'pesinat_tutar': int(float(self.pesinat_tutar_input.text or 0)),
            'taksit_gun': int(self.taksit_gun_spinner.text),
            'taksit_baslangic_ay': int(self.taksit_baslangic_ay_spinner.text),
            'taksit_baslangic_yil': int(self.taksit_baslangic_yil_spinner.text),
            'taksit_bitis_ay': int(self.taksit_bitis_ay_spinner.text),
            'taksit_bitis_yil': int(self.taksit_bitis_yil_spinner.text),
            'hesaplanan_tutar': int(float(self.hesaplanan_tutar_label.text or 0)),
            'taksitleme_tutari': int(float(self.taksitleme_tutari_input.text or 0)) or int(float(self.hesaplanan_tutar_label.text or 0)),
            'odeme_durumu': odeme_durumu_listesi
        }
        data_list.append(new_person)
        with open(self.data_file, 'w', encoding='utf-8') as f:
            json.dump(data_list, f, ensure_ascii=False, indent=4)
        popup = Popup(title='Bilgi', content=Label(text='Kişi-taksit kaydedildi.'), size_hint=(0.7, 0.3))
        popup.open()

    def go_back_to_kisi_ekle_with_data(self, instance):
        self.main_layout.clear_widgets()
        self.create_kisi_ekle_screen()
        if hasattr(self, 'saved_kisi_data'):
            self.ad_soyad_input.text = self.saved_kisi_data.get('ad_soyad', '')
            self.sinif_spinner.text = self.saved_kisi_data.get('sinif', '5')
            self.grup_spinner.text = self.saved_kisi_data.get('grup', '1')
            # === YENİ ALANLAR ===
            self.mod_spinner.text = self.saved_kisi_data.get('mod', 'standart')
            self.baslama_spinner.text = self.saved_kisi_data.get('baslama', 'N')
            # === YENİ ALANLAR SONU ===
            self.ucret_input.text = str(self.saved_kisi_data.get('ucret', 0))
            self.indirim_input.text = str(self.saved_kisi_data.get('indirim', 0))
            self.pesinat_gun_spinner.text = str(self.saved_kisi_data.get('pesinat_gun', 1))
            self.pesinat_ay_spinner.text = str(self.saved_kisi_data.get('pesinat_ay', 1))
            self.pesinat_yil_spinner.text = str(self.saved_kisi_data.get('pesinat_yil', 25))
            self.pesinat_tutar_input.text = str(self.saved_kisi_data.get('pesinat_tutar', 0))
            self.taksit_gun_spinner.text = str(self.saved_kisi_data.get('taksit_gun', 1))
            self.taksit_baslangic_ay_spinner.text = str(self.saved_kisi_data.get('taksit_baslangic_ay', 1))
            self.taksit_baslangic_yil_spinner.text = str(self.saved_kisi_data.get('taksit_baslangic_yil', 25))
            self.taksit_bitis_ay_spinner.text = str(self.saved_kisi_data.get('taksit_bitis_ay', 12))
            self.taksit_bitis_yil_spinner.text = str(self.saved_kisi_data.get('taksit_bitis_yil', 25))
            self.update_hesaplanan_tutar()
    
    def save_kisi_data_for_edit(self):
        self.saved_kisi_data = {
            'ad_soyad': self.ad_soyad_input.text,
            'sinif': self.sinif_spinner.text,
            'grup': self.grup_spinner.text,
            # === YENİ ALANLAR ===
            'mod': self.mod_spinner.text,
            'baslama': self.baslama_spinner.text,
            # === YENİ ALANLAR SONU ===
            'ucret': int(float(self.ucret_input.text or 0)),
            'indirim': int(float(self.indirim_input.text or 0)),
            'pesinat_gun': int(self.pesinat_gun_spinner.text),
            'pesinat_ay': int(self.pesinat_ay_spinner.text),
            'pesinat_yil': int(self.pesinat_yil_spinner.text),
            'pesinat_tutar': int(float(self.pesinat_tutar_input.text or 0)),
            'taksit_gun': int(self.taksit_gun_spinner.text),
            'taksit_baslangic_ay': int(self.taksit_baslangic_ay_spinner.text),
            'taksit_baslangic_yil': int(self.taksit_baslangic_yil_spinner.text),
            'taksit_bitis_ay': int(self.taksit_bitis_ay_spinner.text),
            'taksit_bitis_yil': int(self.taksit_bitis_yil_spinner.text)
        }
    
    def go_back(self, instance):
        self.main_layout.clear_widgets()
        self.create_main_screen()

    def open_ucret_hesaplama(self, instance):
        self.main_layout.clear_widgets()
        self.create_ucret_hesaplama_screen()
    
    def create_ucret_hesaplama_screen(self):
        from kivy.uix.scrollview import ScrollView
        from kivy.uix.gridlayout import GridLayout
        from kivy.uix.boxlayout import BoxLayout
    
        root = BoxLayout(orientation='vertical', padding=5, spacing=5)
    
        # ===== HEADER =====
        header = Label(
            text='ÜCRET HESABI',
            size_hint=(1, 0.08),
            font_size='20sp',
            bold=True,
            halign='center',
            color=self.text_dark
        )
        root.add_widget(header)
    
        # ===== BİRİM ÜCRET =====
        unit = GridLayout(cols=2, size_hint=(1, 0.04), spacing=5)
    
        unit.add_widget(Label(text='BİRİM ÜCRET:', color=self.text_dark))
    
        self.unit_price_input = TextInput(
            multiline=False,
            input_type='number',
            halign='center',
            text='0'
        )
        self.unit_price_input.bind(text=self.update_fee)
    
        unit.add_widget(self.unit_price_input)
        root.add_widget(unit)
    
        # ===== ANA ALAN =====
        main = GridLayout(
            cols=1,
            size_hint=(1, 0.72),
            spacing=8
        )
    
        # ===== SINIF GRID =====
        def class_row(classes):
            grid = GridLayout(
                cols=len(classes),
                spacing=5
            )
    
            for cls in classes:
                box = GridLayout(rows=3, spacing=2)
    
                box.add_widget(Label(
                    text=cls,
                    font_size='13sp',
                    bold=True,
                    color=self.text_dark
                ))
    
                inp = TextInput(
                    multiline=False,
                    input_type='number',
                    halign='center',
                    text='0'
                )
                inp.bind(text=self.update_fee)
                setattr(self, f'input_{cls}', inp)
                box.add_widget(inp)
    
                fee = Label(
                    text='0',
                    font_size='13sp',
                    color=self.accent_color
                )
                setattr(self, f'fee_{cls}', fee)
                box.add_widget(fee)
    
                grid.add_widget(box)
    
            return grid
    
        main.add_widget(class_row(['5','6','7','8']))
        main.add_widget(class_row(['9','10','11','12']))
        main.add_widget(class_row(['M1','M2','M3','M4']))
        main.add_widget(class_row(['MT','G1','G2','G3','GT']))
    
        # ===== ALT TABLO =====
        info = GridLayout(cols=5, spacing=5)
    
        headers = ['', 'Standart', 'Performans', 'Elite', 'Tüm Koç']
        for h in headers:
            info.add_widget(Label(
                text=h,
                font_size='12sp',
                bold=True,
                halign='center',
                color=self.text_dark
            ))
    
        rows = ['6.Ay','7.Ay','Normal']
        keys = ['standart','performans','elite','tumkoc']
    
        for i, r in enumerate(rows):
            info.add_widget(Label(text=r, font_size='12sp', color=self.text_dark))
    
            for key in keys:
                inp = TextInput(multiline=False, input_type='number', text='0',halign='center')
                setattr(self, f'info_input_{key}_{["6ay","7ay","normal"][i]}', inp)
                info.add_widget(inp)
    
        main.add_widget(info)
    
        root.add_widget(main)
    
        # ===== BUTONLAR =====
        btns = BoxLayout(size_hint=(1, 0.1), spacing=5)
    
        btn_kaydet = RoundedButton(text='KAYDET', background_color=self.success_color)
        btn_kaydet.bind(on_press=self.save_ucret_data)
    
        btn_duzelt = RoundedButton(text='DÜZELT', background_color=self.warning_color)
        btn_duzelt.bind(on_press=self.reset_ucret_values)
    
        btn_geri = RoundedButton(text='GERİ', background_color=self.danger_color)
        btn_geri.bind(on_press=self.go_back)
    
        btns.add_widget(btn_kaydet)
        btns.add_widget(btn_duzelt)
        btns.add_widget(btn_geri)
    
        root.add_widget(btns)
    
        self.main_layout.add_widget(root)
        self.load_ucret_saved_data()
    
    def load_ucret_saved_data(self):
        if not os.path.exists(self.data_file):
            return
        try:
            with open(self.data_file, 'r', encoding='utf-8') as f:
                data = json.load(f)
            if not isinstance(data, list) or len(data) == 0:
                return
            ucret_verisi = None
            for item in reversed(data):
                if item.get('ad_soyad') == 'ÜCRET_VERISI':
                    ucret_verisi = item
                    break
            if ucret_verisi:
                self.unit_price_input.text = str(ucret_verisi.get('ucret', 0))
    
                classes = ['5', '6', '7', '8', '9', '10', '11', '12', 'M1', 'M2', 'M3', 'M4', 'MT', 'G1', 'G2', 'G3', 'GT']
                for cls in classes:
                  #  count = ucret_verisi.get(f'sinif_{cls}', 0)
                  #  input_field = getattr(self, f'input_{cls}', None)
                  #  if input_field:
                  #      input_field.text #= str(count)
#
                    count = ucret_verisi.get(f'sinif_{cls}', 0)
                    input_field = getattr(self, f'input_{cls}', None)
                    if input_field:
                        if isinstance(count, float) and count.is_integer():
                            count = int(count)
                        input_field.text = str(count)
    #
                info_keys = ['standart', 'performans', 'elite', 'tumkoc']
                for key in info_keys:
                    # 6.Ay
                    val_6ay = ucret_verisi.get(f'info_{key}_6ay', '0')
                    input_6ay = getattr(self, f'info_input_{key}_6ay', None)
                    if input_6ay:
                        input_6ay.text = str(val_6ay)
                    
                    # 7.Ay
                    val_7ay = ucret_verisi.get(f'info_{key}_7ay', '0')
                    input_7ay = getattr(self, f'info_input_{key}_7ay', None)
                    if input_7ay:
                        input_7ay.text = str(val_7ay)
                    
                    # NORMAL için
                    val_normal = ucret_verisi.get(f'info_{key}_normal', '0')
                    input_normal = getattr(self, f'info_input_{key}_normal', None)
                    if input_normal:
                        input_normal.text = str(val_normal)
    
                self.update_fee(None, "")
        except Exception as e:
            print(f"Veri yükleme hatası: {e}")
    
    def update_fee(self, instance, value):
        try:
            unit_price_text = self.unit_price_input.text or "0"
            unit_price = float(unit_price_text)
            
            # Üstteki sınıfların hesaplanması
            classes = ['5', '6', '7', '8', '9', '10', '11', '12', 'M1', 'M2', 'M3', 'M4', 'MT', 'G1', 'G2', 'G3', 'GT']
            for cls in classes:
                input_field = getattr(self, f'input_{cls}', None)
                fee_label = getattr(self, f'fee_{cls}', None)
                if input_field and fee_label:
                    try:
                        quantity = float(input_field.text or 0)
                        fee = quantity * unit_price
                        fee_label.text = str(int(fee))
                    except ValueError:
                        fee_label.text = '0'

            # Standart, Performans, Elite, Tüm Koç tablosunun hesaplanması
            # ks = birim_ücret * 7.5
            ks = unit_price * 7.5
            
            # Yüzde oranları tablosu
            # [6ay, 7ay, normal]
            oranlar = {
                'standart': [0.69, 0.77, 0.86],
                'performans': [0.74, 0.82, 0.93],
                'elite': [0.80, 0.89, 1.00],
                'tumkoc': [0.75, 0.87, 1.06]
            }
            
            period_keys = ["6ay", "7ay", "normal"]
            
            for key, p_list in oranlar.items():
                for i, period in enumerate(period_keys):
                    input_widget = getattr(self, f'info_input_{key}_{period}', None)
                    if input_widget:
                        raw_val = ks * p_list[i]
                        # yuvarlama
                        # Örn: 5220.30 -> ceil(5220.30 / 50) * 50 = 105 * 50 = 5250
                        rounded_val = math.ceil(raw_val / 100.0) * 100
                        input_widget.text = str(int(rounded_val))

        except ValueError:
            pass
    
    def update_student_monthly_avg(self):
        if not os.path.exists(self.data_file):
            self.avg_student_label.text = "Öğr. Aylık Ort: 0"
            return
            
        try:
            with open(self.data_file, 'r', encoding='utf-8') as f:
                data_list = json.load(f)
            
            total_monthly_fee = 0
            student_count = 0
            
            for item in data_list:
                # 'ÜCRET_VERISI' olmayan her kayıt bir öğrencidir
                if item.get('ad_soyad') != 'ÜCRET_VERISI':
                    # Öğrencinin aylık taksit tutarını al (Önce manuel girilen taksitleme tutarı, yoksa hesaplanan tutar)
                    aylik_tutar = float(item.get('taksitleme_tutari', 0))
                    if aylik_tutar == 0:
                        aylik_tutar = float(item.get('hesaplanan_tutar', 0))
                    
                    if aylik_tutar > 0:
                        total_monthly_fee += aylik_tutar
                        student_count += 1
            
            if student_count > 0:
                monthly_avg = total_monthly_fee / student_count
                self.avg_student_label.text = f"Öğr.Aylık Ort: {int(monthly_avg)}"
            else:
                self.avg_student_label.text = "Öğr.Aylık Ort: 0"
        except Exception as e:
            print(f"Öğrenci ortalaması hesaplama hatası: {e}")
            self.avg_student_label.text = "Öğr. Aylık Ort: 0"
    
    def save_ucret_data(self, instance):
        try:
           # unit_price = float(self.unit_price_input.text or 0)
           #
            unit_price = float((self.unit_price_input.text or '0').replace(',', '.'))
            if unit_price.is_integer():
                unit_price = int(unit_price) 
           #
            if os.path.exists(self.data_file):
                try:
                    with open(self.data_file, 'r', encoding='utf-8') as f:
                        data_list = json.load(f)
                        if not isinstance(data_list, list):
                            data_list = []
                except:
                    data_list = []
            else:
                data_list = []
    
            ucret_verisi = {
                'ad_soyad': 'ÜCRET_VERISI',
                'ucret': unit_price,
                'tarih': datetime.datetime.now().strftime("%d.%m.%Y %H:%M")
            }
    
            classes = ['5', '6', '7', '8', '9', '10', '11', '12', 'M1', 'M2', 'M3', 'M4', 'MT', 'G1', 'G2', 'G3', 'GT']
            for cls in classes:
                input_field = getattr(self, f'input_{cls}', None)
                if input_field:
                    try:
                        metin = (input_field.text or '0').replace(',', '.')
                        ucret_verisi[f'sinif_{cls}'] = float(metin)
                    except Exception:
                        ucret_verisi[f'sinif_{cls}'] = 0

            info_keys = ['standart', 'performans', 'elite', 'tumkoc']
            for key in info_keys:
                # 6.Ay için
                input_6ay = getattr(self, f'info_input_{key}_6ay', None)
                if input_6ay:
                    ucret_verisi[f'info_{key}_6ay'] = input_6ay.text or "0"
                
                # 7.Ay için
                input_7ay = getattr(self, f'info_input_{key}_7ay', None)
                if input_7ay:
                    ucret_verisi[f'info_{key}_7ay'] = input_7ay.text or "0"
                
                # NORMAL için
                input_normal = getattr(self, f'info_input_{key}_normal', None)
                if input_normal:
                    ucret_verisi[f'info_{key}_normal'] = input_normal.text or "0"
    
            found = False
            for i in range(len(data_list) - 1, -1, -1):
                if data_list[i].get('ad_soyad') == 'ÜCRET_VERISI':
                    data_list[i] = ucret_verisi
                    found = True
                    break
            if not found:
                data_list.append(ucret_verisi)
    
            with open(self.data_file, 'w', encoding='utf-8') as f:
                json.dump(data_list, f, ensure_ascii=False, indent=4)
    
            popup = Popup(title='Başarılı', content=Label(text='Ücret bilgileri kaydedildi.'), size_hint=(0.6, 0.3))
            popup.open()
        except Exception as e:
            popup = Popup(title='Hata', content=Label(text=f'Kayıt hatası: {e}'), size_hint=(0.6, 0.4))
            popup.open()
    
    def reset_ucret_values(self, instance):
        self.unit_price_input.text = ''
        classes = ['5', '6', '7', '8', '9', '10', '11', '12', 'M1', 'M2', 'M3', 'M4', 'MT', 'G1', 'G2', 'G3', 'GT']
        for cls in classes:
            input_field = getattr(self, f'input_{cls}', None)
            if input_field:
                input_field.text = '0'
            fee_label = getattr(self, f'fee_{cls}', None)
            if fee_label:
                fee_label.text = '0'
    
        info_keys = ['standart', 'performans', 'elite', 'tumkoc']
        for key in info_keys:
            input_6ay = getattr(self, f'info_input_{key}_6ay', None)
            input_7ay = getattr(self, f'info_input_{key}_7ay', None)
            input_normal = getattr(self, f'info_input_{key}_normal', None)
            if input_6ay:
                input_6ay.text = '0'
            if input_7ay:
                input_7ay.text = '0'
            if input_normal:
                input_normal.text = '0'
    
    def open_tum_kisiler(self, instance):
        self.main_layout.clear_widgets()
        self.create_tum_kisiler_screen()
    
    def create_tum_kisiler_screen(self):
        layout = FloatLayout()
        title_label = Label(
            text='TÜM  KİŞİLER',
            size_hint=(0.8, 0.08),
            pos_hint={'x': 0.30, 'top': 0.97},
            color=self.text_dark,
            bold=True,
            font_size='22sp',
            halign='center'
        )
        layout.add_widget(title_label)
    
        # Arama kutusu - sol üst köşe
        self.arama_input = TextInput(
            multiline=False,
            size_hint=(0.4, 0.04),
            pos_hint={'x': 0.05, 'y': 0.91},
            hint_text='Ad Soyad Girin',
            font_size='16sp',
            halign='left'
        )
        self.arama_input.bind(text=self.filtrele_kisiler)
        layout.add_widget(self.arama_input)
    
        # Sütun başlıkları
        headers = ['Ad Soyad', 'S/G', 'Tarih', 'İzah', 'Ö.nen', 'Ö.cek', 'Kalan']
        col_widths = [0.20, 0.08, 0.14, 0.16, 0.12, 0.12, 0.14]
        start_x = 0.02
        current_x = start_x
        for i, header in enumerate(headers):
            label = Label(
                text=header,
                size_hint=(col_widths[i], 0.05),
                pos_hint={'x': current_x, 'y': 0.85},
                color=self.text_dark,
                font_size='14sp',
                bold=True,
                halign='center'
            )
            layout.add_widget(label)
            current_x += col_widths[i]
    
        # Verileri yükle
        if os.path.exists(self.data_file):
            try:
                with open(self.data_file, 'r', encoding='utf-8') as f:
                    self.kisi_listesi = json.load(f)
                    if not isinstance(self.kisi_listesi, list):
                        self.kisi_listesi = []
            except:
                self.kisi_listesi = []
        else:
            self.kisi_listesi = []
    
        # Alfabetik sıralama (ÜCRET_VERISI hariç)
        self.kisi_listesi = sorted(
            [k for k in self.kisi_listesi if k.get('ad_soyad') != 'ÜCRET_VERISI'],
            key=lambda x: x.get('ad_soyad', '').lower()
        )
    
        # ScrollView ve içerik layout'u
        scroll_view = ScrollView(size_hint=(0.98, 0.6), pos_hint={'x': 0, 'y': 0.25})
        self.tum_kisiler_content_layout = BoxLayout(orientation='vertical', size_hint_y=None, spacing=5)
        self.tum_kisiler_content_layout.bind(minimum_height=self.tum_kisiler_content_layout.setter('height'))
        scroll_view.add_widget(self.tum_kisiler_content_layout)
        layout.add_widget(scroll_view)
    
        # TOPLAM etiketleri
        self.toplam_label = Label(
            text='TOPLAM',
            size_hint=(0.17, 0.05),
            pos_hint={'x': 0.05, 'y': 0.11},
            color=self.text_dark,
            font_size='16sp',
            bold=True,
            halign='left'
        )
        layout.add_widget(self.toplam_label)
    
        self.toplam_odenen_label = Label(
            text='0',
            size_hint=(0.15, 0.05),
            pos_hint={'x': 0.29, 'y': 0.11},
            color=self.success_color,
            font_size='16sp',
            bold=True,
            halign='center'
        )
        layout.add_widget(self.toplam_odenen_label)
    
        self.toplam_odenecek_label = Label(
            text='0',
            size_hint=(0.15, 0.05),
            pos_hint={'x': 0.55, 'y': 0.11},
            color=self.danger_color,
            font_size='16sp',
            bold=True,
            halign='center'
        )
        layout.add_widget(self.toplam_odenecek_label)
    
        self.toplam_kalan_label = Label(
            text='0',
            size_hint=(0.15, 0.05),
            pos_hint={'x': 0.81, 'y': 0.11},
            color=self.warning_color,
            font_size='16sp',
            bold=True,
            halign='center'
        )
        layout.add_widget(self.toplam_kalan_label)
    
        # Butonlar
        btn_geri = RoundedButton(
            text='GERİ',
            size_hint=(0.3, 0.07),
            pos_hint={'x': 0.67, 'y': 0.01},
            background_color=self.danger_color,
            color=self.text_light,
            font_size='16sp',
            bold=True
        )
        btn_geri.bind(on_press=self.go_back)
        layout.add_widget(btn_geri)
    
        btn_tum_sil = RoundedButton(
            text='TÜM SİL',
            size_hint=(0.27, 0.07),
            pos_hint={'x': 0.05, 'y': 0.01},
            background_color=self.danger_color,
            color=self.text_light,
            font_size='16sp',
            bold=True
        )
        btn_tum_sil.bind(on_press=self.show_delete_all_popup)
        layout.add_widget(btn_tum_sil)
    
        self.main_layout.add_widget(layout)
    
        # Başlangıçta tüm listeyi göster
        self.filtrele_kisiler(None, "")

    def filtrele_kisiler(self, instance, value):
        """Arama kutusundaki değere göre kişilere filtre uygular."""
        self.tum_kisiler_content_layout.clear_widgets()
        arama_terimi = tr_lower(value).strip()
        if not arama_terimi:
            filtrelenmis_kisiler = [
                k for k in self.kisi_listesi
                if k.get('ad_soyad') != 'ÜCRET_VERISI'
            ]
        else:
            filtrelenmis_kisiler = [
                k for k in self.kisi_listesi
                if arama_terimi in tr_lower(k.get('ad_soyad', ''))
                and k.get('ad_soyad') != 'ÜCRET_VERISI'
            ]
        total_odenen = 0
        total_odenecek = 0
        for kisi in filtrelenmis_kisiler:
            ad_soyad = kisi.get('ad_soyad', 'Bilinmiyor')
            sinif_grup = f"{kisi.get('sinif', '')}/{kisi.get('grup', '')}"
            odeme_durumu = kisi.get('odeme_durumu', [])
            if not isinstance(odeme_durumu, list):
                odeme_durumu = []
            
            # --- PEŞİNAT ---
            pesinat_tarih = f"{kisi.get('pesinat_gun', 1)}.{kisi.get('pesinat_ay', 1)}.{kisi.get('pesinat_yil', 25)}"
            pesinat_aciklama = "peşinat"
            pesinat_tutar = kisi.get('pesinat_tutar', 0)
            for odeme in odeme_durumu:
                if odeme.get('aciklama') == "peşinat" and odeme.get('tarih') == pesinat_tarih and odeme.get('tip') == 'ana':
                    pesinat_tutar = 0 if odeme.get('is_deleted') else odeme.get('orijinal_tutar', pesinat_tutar)
                    break
            
            pesinat_odemeler = [o for o in odeme_durumu if o.get('aciklama') == pesinat_aciklama and o.get('odenen', 0) > 0]
            toplam_odenen_pesinat = sum(o.get('odenen', 0) for o in pesinat_odemeler)
            kalan_pesinat = pesinat_tutar - toplam_odenen_pesinat

            if pesinat_tutar == 0 and toplam_odenen_pesinat == 0 and kalan_pesinat == 0:
                pass
            else:
                total_odenen += toplam_odenen_pesinat
                total_odenecek += pesinat_tutar
                alt_cizgili_pesinat = (toplam_odenen_pesinat == 0)
                row = FloatLayout(size_hint_y=None, height=90)
                self.create_tum_kisiler_row_with_kalan(row, ad_soyad, sinif_grup, pesinat_tarih, pesinat_aciklama, "0", str(pesinat_tutar), str(pesinat_tutar), alt_cizgili=alt_cizgili_pesinat)
                ayirac_ekle(row)
                self.tum_kisiler_content_layout.add_widget(row)
        
                kalan_guncel = pesinat_tutar
                for odeme in pesinat_odemeler:
                    kalan_guncel -= odeme['odenen']
                    row_alt = FloatLayout(size_hint_y=None, height=70)
                    self.create_tum_kisiler_alt_satir_with_kalan(
                        row_alt, ad_soyad, sinif_grup, odeme['tarih'], odeme['aciklama'],
                        str(odeme['odenen']), "0", str(kalan_guncel)
                    )
                    ayirac_kaldir(row)
                    ayirac_ekle(row_alt)
                    self.tum_kisiler_content_layout.add_widget(row_alt)
    
            # --- TAKSİTLER ---
            taksit_tutari = kisi.get('taksitleme_tutari', kisi.get('hesaplanan_tutar', 0))
            baslangic_ay = kisi.get('taksit_baslangic_ay', 1)
            baslangic_yil = kisi.get('taksit_baslangic_yil', 25)
            bitis_ay = kisi.get('taksit_bitis_ay', 12)
            bitis_yil = kisi.get('taksit_bitis_yil', 25)
            taksit_gun = kisi.get('taksit_gun', 1)
            if baslangic_yil == bitis_yil:
                taksit_sayisi = bitis_ay - baslangic_ay + 1
            else:
                taksit_sayisi = (12 - baslangic_ay + 1) + (bitis_ay)
            current_ay = baslangic_ay
            current_yil = baslangic_yil
            for i in range(taksit_sayisi):
                tarih = f"{taksit_gun}.{current_ay}.{current_yil}"
                aciklama = f"taksit {i+1}"
                if taksit_silindi_mi(odeme_durumu, aciklama):
                    current_ay += 1
                    if current_ay > 12:
                        current_ay = 1
                        current_yil += 1
                    continue
                gercek_tutar = taksit_tutari
                for odeme in odeme_durumu:
                    if odeme.get('aciklama') == aciklama and odeme.get('tarih') == tarih and odeme.get('tip') == 'ana':
                        gercek_tutar = odeme.get('orijinal_tutar', taksit_tutari)
                        break
                
                taksit_odemeler = [o for o in odeme_durumu if o.get('aciklama') == aciklama and o.get('odenen', 0) > 0]
                toplam_odenen_taksit = sum(o.get('odenen', 0) for o in taksit_odemeler)
                kalan_taksit = gercek_tutar - toplam_odenen_taksit

                if gercek_tutar == 0 and toplam_odenen_taksit == 0 and kalan_taksit == 0:
                    pass
                else:
                    total_odenen += toplam_odenen_taksit
                    total_odenecek += gercek_tutar
                    alt_cizgili_taksit = (toplam_odenen_taksit == 0)
                    row = FloatLayout(size_hint_y=None, height=90)
                    self.create_tum_kisiler_row_with_kalan(row, ad_soyad, sinif_grup, tarih, aciklama, "0", str(gercek_tutar), str(gercek_tutar), alt_cizgili=alt_cizgili_taksit)
                    ayirac_ekle(row)
                    self.tum_kisiler_content_layout.add_widget(row)
            
                    kalan_guncel = gercek_tutar
                    for odeme in taksit_odemeler:
                        kalan_guncel -= odeme['odenen']
                        row_alt = FloatLayout(size_hint_y=None, height=70)
                        self.create_tum_kisiler_alt_satir_with_kalan(
                            row_alt, ad_soyad, sinif_grup, odeme['tarih'], odeme['aciklama'],
                            str(odeme['odenen']), "0", str(kalan_guncel)
                        )
                        ayirac_kaldir(row)
                        ayirac_ekle(row_alt)
                        self.tum_kisiler_content_layout.add_widget(row_alt)

                current_ay += 1
                if current_ay > 12:
                    current_ay = 1
                    current_yil += 1
    
        self.toplam_odenen_label.text = str(int(total_odenen))
        self.toplam_odenecek_label.text = str(int(total_odenecek))
        self.toplam_kalan_label.text = str(int(total_odenecek - total_odenen))

    def create_tum_kisiler_row_with_kalan(self, layout, ad_soyad, sinif_grup, tarih, aciklama, odenen, odenecek, kalan, alt_cizgili=False):
        is_odenmemis = (int(odenen) == 0)
        text_color = self.text_dark if is_odenmemis else get_color_from_hex('#666666')
        bold_flag = True if is_odenmemis else False
        ad_soyad_text = f"[u]{ad_soyad}[/u]" if alt_cizgili else ad_soyad
        sinif_grup_text = f"[u]{sinif_grup}[/u]" if alt_cizgili else sinif_grup
        tarih_text = f"[u]{tarih}[/u]" if alt_cizgili else tarih
        aciklama_text = f"[u]{aciklama}[/u]" if alt_cizgili else aciklama
    
        ad_soyad_label = Label(
            text=ad_soyad_text,
            size_hint=(0.14, 1),
            pos_hint={'x': 0.01, 'y': 0},
            color=text_color,
            font_size='14sp',
            halign='left',
            bold=bold_flag,
            markup=True
        )
        layout.add_widget(ad_soyad_label)
        sinif_grup_label = Label(
            text=sinif_grup_text,
            size_hint=(0.12, 1),
            pos_hint={'x': 0.15, 'y': 0},
            color=text_color,
            bold=bold_flag,
            font_size='14sp',
            halign='center',
            markup=True
        )
        layout.add_widget(sinif_grup_label)
        tarih_label = Label(
            text=tarih_text,
            size_hint=(0.12, 1),
            pos_hint={'x': 0.29, 'y': 0},
            color=text_color,
            font_size='14sp',
            halign='center',
            bold=bold_flag,
            markup=True
        )
        layout.add_widget(tarih_label)
        aciklama_label = Label(
            text=aciklama_text,
            size_hint=(0.18, 1),
            pos_hint={'x': 0.45, 'y': 0},
            color=text_color,
            font_size='14sp',
            halign='center',
            bold=bold_flag,
            markup=True
        )
        layout.add_widget(aciklama_label)
        odenen_label = Label(
            text=odenen,
            size_hint=(0.12, 1),
            pos_hint={'x': 0.63, 'y': 0},
            color=self.success_color,
            font_size='14sp',
            halign='center',
            bold=bold_flag
        )
        layout.add_widget(odenen_label)
        odenecek_label = Label(
            text=odenecek,
            size_hint=(0.12, 1),
            pos_hint={'x': 0.75, 'y': 0},
            color=self.danger_color,
            font_size='14sp',
            halign='center',
            bold=bold_flag
        )
        layout.add_widget(odenecek_label)
        kalan_label = Label(
            text=kalan,
            size_hint=(0.14, 1),
            pos_hint={'x': 0.87, 'y': 0},
            color=self.warning_color,
            font_size='14sp',
            bold=True,
            halign='center'
        )
        layout.add_widget(kalan_label) 

    def create_tum_kisiler_alt_satir_with_kalan(self, layout, ad_soyad, sinif_grup, tarih, aciklama, odenen, odenecek, kalan):
        ad_soyad_label = Label(
            text=ad_soyad,
            size_hint=(0.14, 1),
            pos_hint={'x': 0.01, 'y': 0},
            color=get_color_from_hex('#666666'),
            font_size='13sp',
            halign='left'
        )
        layout.add_widget(ad_soyad_label)

        sinif_grup_label = Label(
            text=sinif_grup,
            size_hint=(0.12, 1),
            bold=True,
            pos_hint={'x': 0.15, 'y': 0},
            color=get_color_from_hex('#666666'),
            font_size='13sp',
            halign='center'
        )
        layout.add_widget(sinif_grup_label)

        tarih_label = Label(
            text=tarih,
            size_hint=(0.12, 1),
            pos_hint={'x': 0.29, 'y': 0},
            color=get_color_from_hex('#666666'),
            font_size='13sp',
            halign='center'
        )
        layout.add_widget(tarih_label)

        aciklama_label = Label(
            text=aciklama,
            size_hint=(0.18, 1),
            pos_hint={'x': 0.45, 'y': 0},
            color=get_color_from_hex('#666666'),
            font_size='13sp',
            halign='center'
        )
        layout.add_widget(aciklama_label)

        odenen_label = Label(
            text=odenen,
            size_hint=(0.12, 1),
            pos_hint={'x': 0.63, 'y': 0},
            color=self.success_color,
            font_size='13sp',
            halign='center'
        )
        layout.add_widget(odenen_label)

        odenecek_label = Label(
            text=odenecek,
            size_hint=(0.12, 1),
            pos_hint={'x': 0.75, 'y': 0},
            color=get_color_from_hex('#999999'),
            font_size='13sp',
            halign='center'
        )
        layout.add_widget(odenecek_label)

        kalan_label = Label(
            text=kalan,
            size_hint=(0.14, 1),
            pos_hint={'x': 0.87, 'y': 0},
            color=self.warning_color,
            font_size='13sp',
            bold=True,
            halign='center'
        )
        layout.add_widget(kalan_label)

    def create_kisi_row_with_kalan(self, layout, ad_soyad, sinif_grup, tarih, odenen, odenecek, kalan, y_pos, kisi_verisi):
        ad_soyad_label = Label(
            text=ad_soyad,
            size_hint=(0.25, 1),
            pos_hint={'x': 0.05, 'y': 0},
            color=self.text_dark,
            font_size='14sp',
            halign='left'
        )
        layout.add_widget(ad_soyad_label)
        sinif_grup_label = Label(
            text=sinif_grup,
            size_hint=(0.20, 1),
            pos_hint={'x': 0.30, 'y': 0},
            color=self.text_dark,
            font_size='14sp',
            halign='center'
        )
        layout.add_widget(sinif_grup_label)
        tarih_label = Label(
            text=tarih,
            size_hint=(0.15, 1),
            pos_hint={'x': 0.50, 'y': 0},
            color=self.text_dark,
            font_size='14sp',
            halign='right'
        )
        layout.add_widget(tarih_label)
        odenen_label = Label(
            text=odenen,
            size_hint=(0.15, 1),
            pos_hint={'x': 0.65, 'y': 0},
            color=self.success_color,
            font_size='14sp',
            halign='right'
        )
        layout.add_widget(odenen_label)
        kalan_label = Label(
            text=kalan,
            size_hint=(0.15, 1),
            pos_hint={'x': 0.80, 'y': 0},
            color=self.warning_color,
            font_size='14sp',
            bold=True,
            halign='right'
        )
        layout.add_widget(kalan_label)
        ad_soyad_label.long_press_clock = None
        def on_touch_down(instance, touch):
            if instance.collide_point(*touch.pos):
                def on_long_press(dt):
                    self.edit_person_popup(kisi_verisi)
                instance.long_press_clock = Clock.schedule_once(on_long_press, 1.5)
                return True
            return False
        def on_touch_up(instance, touch):
            if instance.long_press_clock:
                instance.long_press_clock.cancel()
                instance.long_press_clock = None
            return False
        ad_soyad_label.bind(on_touch_down=on_touch_down, on_touch_up=on_touch_up)

    def create_kisi_alt_satir_with_kalan(self, layout, ad_soyad, sinif_grup, tarih, odenen, odenecek, kalan, y_pos, odeme_verisi):
        ad_soyad_label = Label(
            text=ad_soyad,
            size_hint=(0.25, 1),
            pos_hint={'x': 0.05, 'y': 0},
            color=get_color_from_hex('#666666'),
            font_size='13sp',
            halign='left'
        )
        layout.add_widget(ad_soyad_label)
        sinif_grup_label = Label(
            text=sinif_grup,
            size_hint=(0.20, 1),
            pos_hint={'x': 0.30, 'y': 0},
            color=get_color_from_hex('#666666'),
            font_size='13sp',
            halign='center'
        )
        layout.add_widget(sinif_grup_label)
        tarih_label = Label(
            text=tarih,
            size_hint=(0.15, 1),
            pos_hint={'x': 0.50, 'y': 0},
            color=get_color_from_hex('#666666'),
            font_size='13sp',
            halign='right'
        )
        layout.add_widget(tarih_label)
        odenen_label = Label(
            text=odenen,
            size_hint=(0.15, 1),
            pos_hint={'x': 0.65, 'y': 0},
            color=self.success_color,
            font_size='13sp',
            halign='right'
        )
        layout.add_widget(odenen_label)
        kalan_label = Label(
            text=kalan,
            size_hint=(0.15, 1),
            pos_hint={'x': 0.80, 'y': 0},
            color=self.warning_color,
            font_size='13sp',
            bold=True,
            halign='right'
        )
        layout.add_widget(kalan_label)

    def edit_person_popup(self, kisi_verisi):
        content = BoxLayout(orientation='vertical', padding=10, spacing=10)
        title = Label(text=f"{kisi_verisi.get('ad_soyad', 'Bilinmiyor')} - Bilgileri Düzenle", size_hint_y=None, height=40)
        content.add_widget(title)
        input_ad_soyad = TextInput(text=kisi_verisi.get('ad_soyad', ''), hint_text='Ad Soyad', font_size='16sp')
        input_sinif = RoundedSpinner(text=kisi_verisi.get('sinif', '5'), values=['5', '6', '7', '8', '9', '10', '11', '12', 'M1', 'M2', 'M3', 'M4', 'MT', 'G1', 'G2', 'G3', 'GT'], font_size='16sp')
        input_grup = RoundedSpinner(text=kisi_verisi.get('grup', '1'), values=['1', '2', '3', '4', '5', '6'], font_size='16sp')
        input_mod = RoundedSpinner(text=kisi_verisi.get('mod', 'standart'), values=['standart', 'performans', 'elite', 'tüm koç'], font_size='16sp')
        input_baslama = RoundedSpinner(text=kisi_verisi.get('baslama', 'N'), values=['6', '7', 'N'], font_size='16sp')
        
        content.add_widget(Label(text='Ad Soyad:', size_hint_y=None, height=30))
        content.add_widget(input_ad_soyad)
        
        row1 = BoxLayout(size_hint_y=None, height=60, spacing=10)
        col1 = BoxLayout(orientation='vertical', spacing=2)
        col1.add_widget(Label(text='Sınıf:', size_hint_y=None, height=20))
        col1.add_widget(input_sinif)
        col2 = BoxLayout(orientation='vertical', spacing=2)
        col2.add_widget(Label(text='Grup:', size_hint_y=None, height=20))
        col2.add_widget(input_grup)
        row1.add_widget(col1)
        row1.add_widget(col2)
        content.add_widget(row1)
        
        row2 = BoxLayout(size_hint_y=None, height=60, spacing=10)
        col3 = BoxLayout(orientation='vertical', spacing=2)
        col3.add_widget(Label(text='Mod:', size_hint_y=None, height=20))
        col3.add_widget(input_mod)
        col4 = BoxLayout(orientation='vertical', spacing=2)
        col4.add_widget(Label(text='Başlama:', size_hint_y=None, height=20))
        col4.add_widget(input_baslama)
        row2.add_widget(col3)
        row2.add_widget(col4)
        content.add_widget(row2)
        button_layout = BoxLayout(size_hint_y=None, height=60, spacing=5)
        btn_kaydet = RoundedButton(text='Kaydet', size_hint_x=0.5)
        btn_iptal = RoundedButton(text='Vazgeç', size_hint_x=0.5, background_color=self.danger_color)
        button_layout.add_widget(btn_kaydet)
        button_layout.add_widget(btn_iptal)
        content.add_widget(button_layout)
        popup = Popup(title='Kişi Düzenle',
                      content=content,
                      size_hint=(0.8, 0.8),
                      auto_dismiss=False)
        def kaydet_degisiklikler(instance):
            try:
                if os.path.exists(self.data_file):
                    with open(self.data_file, 'r', encoding='utf-8') as f:
                        data_list = json.load(f)
                        if not isinstance(data_list, list):
                            data_list = []
                else:
                    data_list = []
                for i, kisi in enumerate(data_list):
                    if kisi.get('ad_soyad') == kisi_verisi.get('ad_soyad') and \
                       kisi.get('sinif') == kisi_verisi.get('sinif') and \
                       kisi.get('grup') == kisi_verisi.get('grup'):
                        data_list[i]['ad_soyad'] = input_ad_soyad.text
                        data_list[i]['sinif'] = input_sinif.text
                        data_list[i]['grup'] = input_grup.text
                        data_list[i]['mod'] = input_mod.text
                        data_list[i]['baslama'] = input_baslama.text
                        break
                with open(self.data_file, 'w', encoding='utf-8') as f:
                    json.dump(data_list, f, ensure_ascii=False, indent=4)
                popup.dismiss()
                self.main_layout.clear_widgets()
                self.create_tum_kisiler_screen()
            except Exception as e:
                hata_popup = Popup(title='Hata', content=Label(text=f"""Güncelleme hatası:
{e}"""), size_hint=(0.6, 0.4))
                hata_popup.open()
        def iptal_degisiklikler(instance):
            popup.dismiss()
        btn_kaydet.bind(on_press=kaydet_degisiklikler)
        btn_iptal.bind(on_press=iptal_degisiklikler)
        popup.open()

    def show_delete_popup(self, ad_soyad, sinif, grup):
        sinif_grup = f"{sinif}/{grup}"
        content = BoxLayout(orientation='vertical', padding=12, spacing=12)
        title = Label(text=f"{ad_soyad} ({sinif_grup})\nkişisi SİL?", size_hint_y=None, height=80)
        content.add_widget(title)
        btn_yes = RoundedButton(text='Evet', size_hint_y=None, height=80)
        btn_no = RoundedButton(text='Hayır', size_hint_y=None, height=80)
        content.add_widget(btn_yes)
        content.add_widget(btn_no)
        popup = Popup(title='Silme Onayı', content=content, size_hint=(0.6, 0.4), auto_dismiss=False)
        def on_yes(instance):
            self.delete_person(ad_soyad, sinif, grup)
            popup.dismiss()
            self.main_layout.clear_widgets()
            self.create_tum_kisiler_screen()
        def on_no(instance):
            popup.dismiss()
        btn_yes.bind(on_press=on_yes)
        btn_no.bind(on_press=on_no)
        popup.open()

    def delete_person(self, ad_soyad, sinif, grup):
        if not os.path.exists(self.data_file):
            return
        try:
            with open(self.data_file, 'r', encoding='utf-8') as f:
                data_list = json.load(f)
                if not isinstance(data_list, list):
                    data_list = []
        except Exception as e:
            print(f"Veri okuma hatası: {e}")
            return
        filtered_list = [
            k for k in data_list 
            if not (k.get('ad_soyad') == ad_soyad and k.get('sinif') == sinif and k.get('grup') == grup)
        ]
        with open(self.data_file, 'w', encoding='utf-8') as f:
            json.dump(filtered_list, f, ensure_ascii=False, indent=4)
        print(f"Kişi silindi: {ad_soyad}, {sinif}/{grup}")

    def open_bu_ay(self, instance):
        self.main_layout.clear_widgets()
        self.create_bu_ay_screen()

    def create_bu_ay_screen(self):
        layout = FloatLayout()
        title_label = Label(
            text='BU AY ÖDEME',
            size_hint=(0.8, 0.08),
            pos_hint={'x': 0.1, 'top': 0.98},
            color=self.text_dark,
            bold=True,
            font_size='20sp',
            halign='center'
        )
        layout.add_widget(title_label)
        headers = ['Ad Soyad', 'S / G', 'Tarih', 'Ödenen', 'Kalan']
        for i, header in enumerate(headers):
            label = Label(
                text=header,
                size_hint=(0.2 if i == 0 else 0.15 if i == 1 else 0.18 if i == 2 else 0.18, 0.05),
                pos_hint={'x': 0.02 + sum(0.2 if j == 0 else 0.15 if j == 1 else 0.18 if j == 2 else 0.18 for j in range(i)), 'y': 0.85},
                color=self.text_dark,
                font_size='14sp',
                bold=True,
                halign='center'
            )
            layout.add_widget(label)
        bu_ay = datetime.datetime.now().month
        bu_yil = datetime.datetime.now().year % 100
        if os.path.exists(self.data_file):
            try:
                with open(self.data_file, 'r', encoding='utf-8') as f:
                    self.kisi_listesi = json.load(f)
                    if not isinstance(self.kisi_listesi, list):
                        self.kisi_listesi = []
            except:
                self.kisi_listesi = []
        else:
            self.kisi_listesi = []
        scroll_view = ScrollView(size_hint=(0.9, 0.7), pos_hint={'x': 0, 'y': 0.15})
        content_layout = BoxLayout(orientation='vertical', size_hint_y=None, spacing=5)
        content_layout.bind(minimum_height=content_layout.setter('height'))
        scroll_view.add_widget(content_layout)
        layout.add_widget(scroll_view)
        total_odenen = 0
        total_odenecek = 0
        total_kalan = 0
        odeme_kayitlari = []
        for kisi in self.kisi_listesi:
            if kisi.get('ad_soyad') == 'ÜCRET_VERISI':
                continue
            ad_soyad = kisi.get('ad_soyad', 'Bilinmiyor')
            sinif_grup = f"{kisi.get('sinif', '')}/{kisi.get('grup', '')}"
            odeme_durumu = kisi.get('odeme_durumu', [])
            if not isinstance(odeme_durumu, list):
                odeme_durumu = []
            # Peşinat kontrolü
            pesinat_tarih_str = f"{kisi.get('pesinat_gun', 1)}.{kisi.get('pesinat_ay', 1)}.{kisi.get('pesinat_yil', 25)}"
            try:
                pesinat_tarih = datetime.datetime.strptime(pesinat_tarih_str, "%d.%m.%y")
                if pesinat_tarih.month == bu_ay and pesinat_tarih.year % 100 == bu_yil:
                    pesinat_tutar = kisi.get('pesinat_tutar', 0)
                    if any(o.get('aciklama') == "peşinat" and o.get('tip') == 'ana' and o.get('is_deleted') for o in odeme_durumu):
                        pesinat_tutar = 0
                    pesinat_odemeler = [
                        o for o in odeme_durumu
                        if o.get('aciklama') == "peşinat" and o.get('tarih') == pesinat_tarih_str
                    ]
                    toplam_odenen = sum(o.get('odenen', 0) for o in pesinat_odemeler)
                    odenecek = pesinat_tutar - toplam_odenen
                    kalan = odenecek
                    total_odenen += toplam_odenen
                    total_odenecek += odenecek
                    total_kalan += kalan
                    odeme_kayitlari.append({
                        'ad_soyad': ad_soyad,
                        'sinif_grup': sinif_grup,
                        'odenen': 0,
                        'odenecek': odenecek,
                        'kalan': kalan,
                        'tarih': pesinat_tarih_str,
                        'aciklama': 'Peşinat',
                        'is_alt_satir': False
                    })
                    kalan_guncel = kalan
                    for odeme in pesinat_odemeler:
                        kalan_guncel -= odeme['odenen']
                        odeme_kayitlari.append({
                            'ad_soyad': ad_soyad,
                            'sinif_grup': sinif_grup,
                            'odenen': odeme['odenen'],
                            'odenecek': 0,
                            'kalan': kalan_guncel,
                            'tarih': odeme['tarih'],
                            'aciklama': 'Ödeme Alındı',
                            'is_alt_satir': True
                        })
            except ValueError:
                pass
            # Taksitler
            taksit_tutari = kisi.get('taksitleme_tutari', kisi.get('hesaplanan_tutar', 0))
            taksit_gun = kisi.get('taksit_gun', 1)
            baslangic_ay = int(kisi.get('taksit_baslangic_ay', 1))
            baslangic_yil = int(kisi.get('taksit_baslangic_yil', 25))
            bitis_ay = int(kisi.get('taksit_bitis_ay', 12))
            bitis_yil = int(kisi.get('taksit_bitis_yil', 25))
            if baslangic_yil == bitis_yil:
                taksit_sayisi = bitis_ay - baslangic_ay + 1
            else:
                taksit_sayisi = (12 - baslangic_ay + 1) + (bitis_ay)
            current_ay = baslangic_ay
            current_yil = baslangic_yil
            for i in range(taksit_sayisi):
                if current_ay == bu_ay and current_yil == bu_yil and not taksit_silindi_mi(odeme_durumu, f"taksit {i+1}"):
                    tarih_str = f"{taksit_gun}.{current_ay}.{current_yil}"
                    aciklama = f"taksit {i+1}"
                    taksit_odemeler = [
                        o for o in odeme_durumu
                        if o.get('aciklama') == aciklama and o.get('tarih') == tarih_str
                    ]
                    toplam_odenen = sum(o.get('odenen', 0) for o in taksit_odemeler)
                    odenecek = taksit_tutari - toplam_odenen
                    kalan = odenecek
                    total_odenen += toplam_odenen
                    total_odenecek += odenecek
                    total_kalan += kalan
                    odeme_kayitlari.append({
                        'ad_soyad': ad_soyad,
                        'sinif_grup': sinif_grup,
                        'odenen': 0,
                        'odenecek': odenecek,
                        'kalan': kalan,
                        'tarih': tarih_str,
                        'aciklama': aciklama,
                        'is_alt_satir': False
                    })
                    kalan_guncel = kalan
                    for odeme in taksit_odemeler:
                        kalan_guncel -= odeme['odenen']
                        odeme_kayitlari.append({
                            'ad_soyad': ad_soyad,
                            'sinif_grup': sinif_grup,
                            'odenen': odeme['odenen'],
                            'odenecek': 0,
                            'kalan': kalan_guncel,
                            'tarih': odeme['tarih'],
                            'aciklama': 'Ödeme Alındı',
                            'is_alt_satir': True
                        })
                current_ay += 1
                if current_ay > 12:
                    current_ay = 1
                    current_yil += 1
        for _idx, kayit in enumerate(odeme_kayitlari):
            row_layout = FloatLayout(size_hint_y=None, height=70 if kayit['is_alt_satir'] else 50)
            font_size = '13sp' if kayit['is_alt_satir'] else '14sp'
            color = get_color_from_hex('#666666') if kayit['is_alt_satir'] else self.text_dark
            ad_soyad_label = Label(
                text=kayit['ad_soyad'],
                size_hint=(0.25, 1),
                pos_hint={'x': 0.05, 'y': 0},
                color=color,
                font_size=font_size,
                halign='left'
            )
            row_layout.add_widget(ad_soyad_label)
            sinif_grup_label = Label(
                text=kayit['sinif_grup'],
                size_hint=(0.20, 1),
                pos_hint={'x': 0.25, 'y': 0},
                color=color,
                font_size=font_size,
                halign='center'
            )
            row_layout.add_widget(sinif_grup_label)
            tarih_label = Label(
                text=kayit['tarih'],
                size_hint=(0.18, 1),
                pos_hint={'x': 0.42, 'y': 0},
                color=color,
                font_size=font_size,
                halign='right'
            )
            row_layout.add_widget(tarih_label)
            odenen_label = Label(
                text=str(int(kayit['odenen'])),
                size_hint=(0.15, 1),
                pos_hint={'x': 0.67, 'y': 0},
                color=self.success_color,
                font_size=font_size,
                halign='center'
            )
            row_layout.add_widget(odenen_label)
            kalan_label = Label(
                text=str(int(kayit['kalan'])),
                size_hint=(0.15, 1),
                pos_hint={'x': 0.85, 'y': 0},
                color=self.warning_color,
                font_size=font_size,
                bold=True,
                halign='center'
            )
            row_layout.add_widget(kalan_label)
            # Ayraç: ana satırdan sonra alt satır geliyorsa çizgi grubun sonuna konur
            _sonraki_alt = (_idx + 1 < len(odeme_kayitlari)) and odeme_kayitlari[_idx + 1]['is_alt_satir']
            if not _sonraki_alt:
                ayirac_ekle(row_layout)
            content_layout.add_widget(row_layout)
        total_kalan = total_odenecek - total_odenen
        toplam_label = Label(
            text='TOPLAM',
            size_hint=(0.17, 0.05),
            pos_hint={'x': 0.05, 'y': 0.11},
            color=self.text_dark,
            font_size='16sp',
            bold=True,
            halign='left'
        )
        layout.add_widget(toplam_label)
        toplam_odenen_label = Label(
            text=str(int(total_odenen)),
            size_hint=(0.15, 0.05),
            pos_hint={'x': 0.29, 'y': 0.11},
            color=self.success_color,
            font_size='16sp',
            bold=True,
            halign='center'
        )
        layout.add_widget(toplam_odenen_label)
        toplam_odenecek_label = Label(
            text=str(int(total_odenecek)),
            size_hint=(0.15, 0.05),
            pos_hint={'x': 0.55, 'y': 0.11},
            color=self.danger_color,
            font_size='16sp',
            bold=True,
            halign='center'
        )
        layout.add_widget(toplam_odenecek_label)
        toplam_kalan_label = Label(
            text=str(int(total_kalan)),
            size_hint=(0.15, 0.05),
            pos_hint={'x': 0.81, 'y': 0.11},
            color=self.warning_color,
            font_size='16sp',
            bold=True,
            halign='center'
        )
        layout.add_widget(toplam_kalan_label)

        btn_geri = RoundedButton(
            text='GERİ',
            size_hint=(0.3, 0.07),
            pos_hint={'x': 0.67, 'y': 0.01},
            background_color=self.danger_color,
            color=self.text_light,
            font_size='16sp',
            bold=True
        )
        btn_geri.bind(on_press=self.go_back)
        layout.add_widget(btn_geri)
        self.main_layout.add_widget(layout)

    def open_rapor(self, instance):
        self.main_layout.clear_widgets()
        self.create_rapor_screen()
    
    def create_rapor_screen(self):
        layout = FloatLayout()
        title_label = Label(
            text='RAPOR',
            size_hint=(0.6, 0.05),
            pos_hint={'x': 0.2, 'top': 0.99},
            color=self.text_dark,
            bold=True,
            font_size='20sp',
            halign='center'
        )
        layout.add_widget(title_label)
    
        tarih1_label = Label(
            text='TARİH 1',
            size_hint=(0.2, 0.05),
            pos_hint={'x': 0.1, 'y': 0.92},
            color=self.text_dark,
            font_size='14sp',
            bold=True
        )
        layout.add_widget(tarih1_label)
        self.tarih1_gun_spinner = RoundedSpinner(text='01', values=[f"{i:02d}" for i in range(1, 32)], size_hint=(0.1, 0.06), pos_hint={'x': 0.1, 'y': 0.85}, font_size='14sp')
        self.tarih1_ay_spinner = RoundedSpinner(text='01', values=[f"{i:02d}" for i in range(1, 13)], size_hint=(0.1, 0.06), pos_hint={'x': 0.21, 'y': 0.85}, font_size='14sp')
        self.tarih1_ay_spinner.bind(text=self.update_day_spinners)
        self.tarih1_yil_spinner = RoundedSpinner(text='25', values=[str(i) for i in range(25, 33)], size_hint=(0.15, 0.06), pos_hint={'x': 0.32, 'y': 0.85}, font_size='14sp')
        self.tarih1_yil_spinner.bind(text=self.update_day_spinners)
        layout.add_widget(self.tarih1_gun_spinner)
        layout.add_widget(self.tarih1_ay_spinner)
        layout.add_widget(self.tarih1_yil_spinner)
    
        tarih2_label = Label(
            text='TARİH 2',
            size_hint=(0.2, 0.05),
            pos_hint={'x': 0.70, 'y': 0.92},
            color=self.text_dark,
            halign='right',
            font_size='14sp',
            bold=True
        )
        layout.add_widget(tarih2_label)
        self.tarih2_gun_spinner = RoundedSpinner(text='31', values=[f"{i:02d}" for i in range(1, 32)], size_hint=(0.1, 0.06), pos_hint={'x': 0.55, 'y': 0.85}, font_size='14sp')
        self.tarih2_ay_spinner = RoundedSpinner(text='12', values=[f"{i:02d}" for i in range(1, 13)], size_hint=(0.1, 0.06), pos_hint={'x': 0.66, 'y': 0.85}, font_size='14sp')
        self.tarih2_ay_spinner.bind(text=self.update_day_spinners)
        self.tarih2_yil_spinner = RoundedSpinner(text='25', values=[str(i) for i in range(25, 33)], size_hint=(0.15, 0.06), pos_hint={'x': 0.77, 'y': 0.85}, font_size='14sp')
        self.tarih2_yil_spinner.bind(text=self.update_day_spinners)
        layout.add_widget(self.tarih2_gun_spinner)
        layout.add_widget(self.tarih2_ay_spinner)
        layout.add_widget(self.tarih2_yil_spinner)
    
        # Başlangıçta gün spinner'larını güncelle
        self.update_day_spinners(None, None)
    
        # Sütun başlıkları
        headers = ['Ad', 'S/G', 'Tarih', 'İzah', 'Ö.nen', 'Ö.cek', 'Kalan']
        col_widths = [0.14, 0.11, 0.13, 0.17, 0.15, 0.15, 0.15]
        start_x = 0.01
        current_x = start_x
        for i, header in enumerate(headers):
            label = Label(
                text=header,
                size_hint=(col_widths[i], 0.06),
                pos_hint={'x': current_x, 'y': 0.80},
                color=self.text_dark,
                font_size='14sp',
                bold=True,
                halign='center'
            )
            layout.add_widget(label)
            current_x += col_widths[i]
    
        self.liste_layout = ScrollView(size_hint=(0.98, 0.65), pos_hint={'x': 0.01, 'y': 0.15})
        content_layout = BoxLayout(orientation='vertical', size_hint_y=None, spacing=5)
        content_layout.bind(minimum_height=content_layout.setter('height'))
        self.liste_layout.add_widget(content_layout)
        layout.add_widget(self.liste_layout)
    
        # Toplam satırı
        toplam_label = Label(
            text='TOPLAM',
            size_hint=(0.17, 0.05),
            pos_hint={'x': 0.05, 'y': 0.11},
            color=self.text_dark,
            font_size='16sp',
            bold=True,
            halign='left'
        )
        layout.add_widget(toplam_label)
        self.toplam_odenen_label = Label(
            text='0',
            size_hint=(0.15, 0.05),
            pos_hint={'x': 0.29, 'y': 0.11},
            color=self.success_color,
            font_size='16sp',
            bold=True,
            halign='center'
        )
        layout.add_widget(self.toplam_odenen_label)
        self.toplam_odenecek_label = Label(
            text='0',
            size_hint=(0.15, 0.05),
            pos_hint={'x': 0.55, 'y': 0.11},
            color=self.danger_color,
            font_size='16sp',
            bold=True,
            halign='center'
        )
        layout.add_widget(self.toplam_odenecek_label)
        self.toplam_kalan_label = Label(
            text='0',
            size_hint=(0.15, 0.05),
            pos_hint={'x': 0.81, 'y': 0.11},
            color=self.warning_color,
            font_size='16sp',
            bold=True,
            halign='center'
        )
        layout.add_widget(self.toplam_kalan_label)
    
        btn_listele = RoundedButton(
            text='LİSTELE',
            size_hint=(0.27, 0.07),
            pos_hint={'x': 0.05, 'y': 0.01},
            background_color=self.success_color,
            color=self.text_light,
            font_size='16sp',
            bold=True
        )
        btn_listele.bind(on_press=self.listele)
        layout.add_widget(btn_listele)
    
        btn_geri = RoundedButton(
            text='GERİ',
            size_hint=(0.3, 0.07),
            pos_hint={'x': 0.67, 'y': 0.01},
            background_color=self.danger_color,
            color=self.text_light,
            font_size='16sp',
            bold=True
        )
        btn_geri.bind(on_press=self.go_back)
        layout.add_widget(btn_geri)
    
        self.main_layout.add_widget(layout)
    
    def create_rapor_row_with_kalan(self, layout, ad_soyad, sinif_grup, tarih, aciklama, odenen, odenecek, kalan, odenen_miktar=0, alt_cizgili=False):
        try:
            kalan_tutar = int(float(kalan))
        except:
            kalan_tutar = 0
            
        is_borclu = (kalan_tutar > 0)
        text_color = self.text_dark if is_borclu else get_color_from_hex('#666666')
        bold_flag = True if is_borclu else False
        
        if is_borclu:
            alt_cizgili = True
    
        ad_soyad_text = f"[u]{ad_soyad}[/u]" if alt_cizgili else ad_soyad
        sinif_grup_text = f"[u]{sinif_grup}[/u]" if alt_cizgili else sinif_grup
        tarih_text = f"[u]{tarih}[/u]" if alt_cizgili else tarih
        aciklama_text = f"[u]{aciklama}[/u]" if alt_cizgili else aciklama
    
        ad_soyad_label = Label(
            text=ad_soyad_text,
            size_hint=(0.12, 1),
            pos_hint={'x': 0.01, 'y': 0},
            color=text_color,
            font_size='14sp',
            halign='left',
            bold=bold_flag,
            markup=True
        )
        layout.add_widget(ad_soyad_label)
    
        sinif_grup_label = Label(
            text=sinif_grup_text,
            size_hint=(0.08, 1),
            pos_hint={'x': 0.14, 'y': 0},
            color=text_color,
            font_size='14sp',
            halign='center',
            bold=bold_flag,
            markup=True
        )
        layout.add_widget(sinif_grup_label)
    
        tarih_label = Label(
            text=tarih_text,
            size_hint=(0.13, 1),
            pos_hint={'x': 0.26, 'y': 0},
            color=text_color,
            font_size='14sp',
            halign='center',
            bold=bold_flag,
            markup=True
        )
        layout.add_widget(tarih_label)
    
        aciklama_label = Label(
            text=aciklama_text,
            size_hint=(0.17, 1),
            pos_hint={'x': 0.39, 'y': 0},
            color=text_color,
            font_size='14sp',
            halign='center',
            bold=bold_flag,
            markup=True
        )
        layout.add_widget(aciklama_label)
    
        odenen_label = Label(
            text=odenen,
            size_hint=(0.15, 1),
            pos_hint={'x': 0.56, 'y': 0},
            color=self.success_color,
            font_size='14sp',
            halign='center',
            bold=bold_flag
        )
        layout.add_widget(odenen_label)
    
        odenecek_label = Label(
            text=odenecek,
            size_hint=(0.15, 1),
            pos_hint={'x': 0.71, 'y': 0},
            color=self.danger_color,
            font_size='14sp',
            halign='center',
            bold=bold_flag
        )
        layout.add_widget(odenecek_label)
    
        kalan_label = Label(
            text=kalan,
            size_hint=(0.15, 1),
            pos_hint={'x': 0.86, 'y': 0},
            color=self.warning_color,
            font_size='14sp',
            bold=True,
            halign='center'
        )
        layout.add_widget(kalan_label)
    
    def create_rapor_alt_satir_with_kalan(self, layout, ad_soyad, sinif_grup, tarih, aciklama, odenen, odenecek, kalan, odenen_miktar=0):
        try:
            kalan_tutar = int(float(kalan))
        except:
            kalan_tutar = 0
            
        is_borclu = (kalan_tutar > 0)
        text_color = self.text_dark if is_borclu else get_color_from_hex('#666666')
        bold_flag = True if is_borclu else False
    
        ad_soyad_label = Label(
            text=ad_soyad,
            size_hint=(0.13, 1),
            pos_hint={'x': 0.01, 'y': 0},
            color=text_color,
            font_size='13sp',
            halign='left',
            bold=bold_flag
        )
        layout.add_widget(ad_soyad_label)
        sinif_grup_label = Label(
            text=sinif_grup,
            size_hint=(0.08, 1),
            pos_hint={'x': 0.15, 'y': 0},
            color=text_color,
            font_size='13sp',
            halign='center',
            bold=bold_flag
        )
        layout.add_widget(sinif_grup_label)
        tarih_label = Label(
            text=tarih,
            size_hint=(0.13, 1),
            pos_hint={'x': 0.26, 'y': 0},
            color=text_color,
            font_size='13sp',
            halign='center',
            bold=bold_flag
        )
        layout.add_widget(tarih_label)
        aciklama_label = Label(
            text=aciklama,
            size_hint=(0.17, 1),
            pos_hint={'x': 0.39, 'y': 0},
            color=text_color,
            font_size='13sp',
            halign='center',
            bold=bold_flag
        )
        layout.add_widget(aciklama_label)
        odenen_label = Label(
            text=odenen,
            size_hint=(0.15, 1),
            pos_hint={'x': 0.56, 'y': 0},
            color=self.success_color,
            font_size='13sp',
            halign='center',
            bold=bold_flag
        )
        layout.add_widget(odenen_label)
        odenecek_label = Label(
            text=odenecek,
            size_hint=(0.15, 1),
            pos_hint={'x': 0.71, 'y': 0},
            color=get_color_from_hex('#999999'),
            font_size='13sp',
            halign='center',
            bold=bold_flag
        )
        layout.add_widget(odenecek_label)
        kalan_label = Label(
            text=kalan,
            size_hint=(0.15, 1),
            pos_hint={'x': 0.86, 'y': 0},
            color=self.warning_color,
            font_size='13sp',
            bold=True,
            halign='center'
        )
        layout.add_widget(kalan_label)
    
    def listele(self, instance):
        self.liste_layout.children[0].clear_widgets()
        total_odenen = 0
        total_odenecek = 0
        try:
            def convert_to_full_year(short_year_str):
                yil = int(short_year_str)
                return 2000 + yil if 0 <= yil <= 99 else yil
            gun1 = self.tarih1_gun_spinner.text
            ay1 = self.tarih1_ay_spinner.text
            yil1 = convert_to_full_year(self.tarih1_yil_spinner.text)
            tarih1 = datetime.datetime.strptime(f"{gun1}.{ay1}.{yil1}", "%d.%m.%Y")
            gun2 = self.tarih2_gun_spinner.text
            ay2 = self.tarih2_ay_spinner.text
            yil2 = convert_to_full_year(self.tarih2_yil_spinner.text)
            tarih2 = datetime.datetime.strptime(f"{gun2}.{ay2}.{yil2}", "%d.%m.%Y")
            if tarih1 > tarih2:
                Popup(title='Hata', content=Label(text='Tarih 1, Tarih 2\'den büyük olamaz!'), size_hint=(0.6, 0.3)).open()
                return
        except ValueError:
            Popup(title='Hata', content=Label(text='Tarih formatı hatalı. Lütfen seçtiğiniz ayın gün sayısını kontrol edin (Örn: Kasım 30 çeker).'), size_hint=(0.6, 0.3)).open()
            return
        except Exception as e:
            Popup(title='Hata', content=Label(text=f'Beklenmedik bir hata oluştu: {e}'), size_hint=(0.6, 0.3)).open()
            return
    
        if os.path.exists(self.data_file):
            try:
                with open(self.data_file, 'r', encoding='utf-8') as f:
                    kisi_listesi = json.load(f)
                    if not isinstance(kisi_listesi, list):
                        kisi_listesi = []
            except:
                kisi_listesi = []
        else:
            kisi_listesi = []
    
        for kisi in kisi_listesi:
            if kisi.get('ad_soyad') == 'ÜCRET_VERISI':
                continue
            ad_soyad = kisi.get('ad_soyad', 'Bilinmiyor')
            sinif_grup = f"{kisi.get('sinif', '')}/{kisi.get('grup', '')}"
            odeme_durumu = kisi.get('odeme_durumu', [])
            if not isinstance(odeme_durumu, list):
                odeme_durumu = []
    
            odeme_durumu.sort(key=lambda x: x.get('tarih_kaydi', ''))
    
            # --- PEŞİNAT ---
            pesinat_tarih = f"{kisi.get('pesinat_gun', 1)}.{kisi.get('pesinat_ay', 1)}.{kisi.get('pesinat_yil', 25)}"
            pesinat_aciklama = "peşinat"
            pesinat_tutar = kisi.get('pesinat_tutar', 0)
            for odeme in odeme_durumu:
                if odeme.get('aciklama') == "peşinat" and odeme.get('tarih') == pesinat_tarih and odeme.get('tip') == 'ana':
                    pesinat_tutar = 0 if odeme.get('is_deleted') else odeme.get('orijinal_tutar', pesinat_tutar)
                    break
    
            try:
                pesinat_tarih_obj = datetime.datetime.strptime(pesinat_tarih, "%d.%m.%y")
                if tarih1 <= pesinat_tarih_obj <= tarih2:
                    toplam_odenen_pesinat = sum(o.get('odenen', 0) for o in odeme_durumu if o.get('aciklama') == pesinat_aciklama and o.get('odenen', 0) > 0)
                    kalan_pesinat = pesinat_tutar - toplam_odenen_pesinat
    
                    if pesinat_tutar == 0 and toplam_odenen_pesinat == 0 and kalan_pesinat == 0:
                        pass
                    else:
                        total_odenecek += pesinat_tutar
                        total_odenen += toplam_odenen_pesinat
    
                        pesinat_alt_satir_var = any(
                            o.get('aciklama') == pesinat_aciklama and o.get('odenen', 0) > 0
                            for o in odeme_durumu
                        )
                        alt_cizgili_pesinat = not pesinat_alt_satir_var
    
                        row_layout = FloatLayout(size_hint_y=None, height=90)
                        self.create_rapor_row_with_kalan(
                            row_layout, ad_soyad, sinif_grup, pesinat_tarih, "pşnt",
                            str(int(toplam_odenen_pesinat)), str(int(pesinat_tutar)), str(int(kalan_pesinat)),
                            odenen_miktar=toplam_odenen_pesinat,
                            alt_cizgili=alt_cizgili_pesinat
                        )
                        ayirac_ekle(row_layout)
                        self.liste_layout.children[0].add_widget(row_layout)
    
                        kalan_guncel = pesinat_tutar
                        for odeme in odeme_durumu:
                            if odeme.get('aciklama') == pesinat_aciklama and odeme.get('odenen', 0) > 0:
                                odenen_miktar = odeme['odenen']
                                kalan_guncel -= odenen_miktar
                                row_layout_alt = FloatLayout(size_hint_y=None, height=70)
                                aciklama_kisaltma = "pşnt" if odeme['aciklama'] == "peşinat" else odeme['aciklama']
                                self.create_rapor_alt_satir_with_kalan(
                                    row_layout_alt, ad_soyad, sinif_grup, odeme['tarih'], aciklama_kisaltma,
                                    str(odenen_miktar), "0", str(kalan_guncel), odenen_miktar
                                )
                                ayirac_kaldir(row_layout)
                                ayirac_ekle(row_layout_alt)
                                self.liste_layout.children[0].add_widget(row_layout_alt)
            except ValueError:
                pass
    
            # --- TAKSİTLER ---
            baslangic_ay = int(kisi.get('taksit_baslangic_ay', 1))
            baslangic_yil = int(kisi.get('taksit_baslangic_yil', 25))
            bitis_ay = int(kisi.get('taksit_bitis_ay', 12))
            bitis_yil = int(kisi.get('taksit_bitis_yil', 25))
            taksit_tutari = kisi.get('taksitleme_tutari', kisi.get('hesaplanan_tutar', 0))
            taksit_gun = int(kisi.get('taksit_gun', 1))
    
            if baslangic_yil == bitis_yil:
                taksit_sayisi = bitis_ay - baslangic_ay + 1
            else:
                taksit_sayisi = (12 - baslangic_ay + 1) + (bitis_ay)
    
            current_ay = baslangic_ay
            current_yil = baslangic_yil
    
            for i in range(taksit_sayisi):
                tarih = f"{taksit_gun}.{current_ay}.{current_yil}"
                aciklama = f"taksit {i+1}"
                if taksit_silindi_mi(odeme_durumu, aciklama):
                    current_ay += 1
                    if current_ay > 12:
                        current_ay = 1
                        current_yil += 1
                    continue
                gercek_tutar = taksit_tutari
                for odeme in odeme_durumu:
                    if odeme.get('aciklama') == aciklama and odeme.get('tarih') == tarih and odeme.get('tip') == 'ana':
                        gercek_tutar = odeme.get('orijinal_tutar', taksit_tutari)
                        break
    
                try:
                    taksit_tarih_obj = datetime.datetime.strptime(tarih, "%d.%m.%y")
                    if tarih1 <= taksit_tarih_obj <= tarih2:
                        toplam_odenen_taksit = sum(o.get('odenen', 0) for o in odeme_durumu if o.get('aciklama') == aciklama and o.get('odenen', 0) > 0)
                        kalan_taksit = gercek_tutar - toplam_odenen_taksit
    
                        if gercek_tutar == 0 and toplam_odenen_taksit == 0 and kalan_taksit == 0:
                            current_ay += 1
                            if current_ay > 12:
                                current_ay = 1
                                current_yil += 1
                            continue
    
                        total_odenecek += gercek_tutar
                        total_odenen += toplam_odenen_taksit
    
                        taksit_alt_satir_var = any(
                            o.get('aciklama') == aciklama and o.get('odenen', 0) > 0
                            for o in odeme_durumu
                        )
                        alt_cizgili_taksit = not taksit_alt_satir_var
    
                        row_layout = FloatLayout(size_hint_y=None, height=90)
                        aciklama_kisaltma = f"tks{i+1}"
                        self.create_rapor_row_with_kalan(
                            row_layout, ad_soyad, sinif_grup, tarih, aciklama_kisaltma,
                            str(int(toplam_odenen_taksit)), str(int(gercek_tutar)), str(int(kalan_taksit)),
                            odenen_miktar=toplam_odenen_taksit,
                            alt_cizgili=alt_cizgili_taksit
                        )
                        ayirac_ekle(row_layout)
                        self.liste_layout.children[0].add_widget(row_layout)
    
                        kalan_guncel = gercek_tutar
                        for odeme in odeme_durumu:
                            if odeme.get('aciklama') == aciklama and odeme.get('odenen', 0) > 0:
                                odenen_miktar = odeme['odenen']
                                kalan_guncel -= odenen_miktar
                                row_layout_alt = FloatLayout(size_hint_y=None, height=70)
                                aciklama_text = odeme['aciklama']
                                if aciklama_text.startswith('taksit '):
                                    taksit_no = aciklama_text.replace('taksit ', '')
                                    aciklama_kisaltma = f"tks{taksit_no}"
                                elif aciklama_text == "peşinat":
                                    aciklama_kisaltma = "pşnt"
                                else:
                                    aciklama_kisaltma = aciklama_text
                                self.create_rapor_alt_satir_with_kalan(
                                    row_layout_alt, ad_soyad, sinif_grup, odeme['tarih'], aciklama_kisaltma,
                                    str(odenen_miktar), "0", str(kalan_guncel), odenen_miktar
                                )
                                ayirac_kaldir(row_layout)
                                ayirac_ekle(row_layout_alt)
                                self.liste_layout.children[0].add_widget(row_layout_alt)
                except ValueError:
                    pass
    
                current_ay += 1
                if current_ay > 12:
                    current_ay = 1
                    current_yil += 1
    
        total_kalan = total_odenecek - total_odenen
        self.toplam_odenen_label.text = str(int(total_odenen))
        self.toplam_odenecek_label.text = str(int(total_odenecek))
        self.toplam_kalan_label.text = str(int(total_kalan))
        
    def open_ara(self, instance):
        self.main_layout.clear_widgets()
        self.create_ara_screen()
#**   
    def create_ara_screen(self):
        layout = FloatLayout()
        self.ara_title_label = Label(
            text='Kişi Ara',
            size_hint=(0.8, 0.08),
            pos_hint={'x': 0.1, 'top': 0.98},
            color=self.text_dark,
            bold=True,
            font_size='20sp',
            halign='center',
            markup=True
        )
        layout.add_widget(self.ara_title_label)
        self.arama_input = TextInput(
            multiline=False,
            size_hint=(0.8, 0.04),
            pos_hint={'x': 0.1, 'y': 0.84},
            hint_text='Ad Soyad Girin',
            font_size='16sp',
            halign='center'
        )
        self.arama_input.bind(text=self.ara_kisiler)
        layout.add_widget(self.arama_input)
        scroll_view = ScrollView(size_hint=(1, 0.7), pos_hint={'x': 0, 'y': 0.11})
        content_layout = BoxLayout(orientation='vertical', size_hint_y=None, spacing=5)
        content_layout.bind(minimum_height=content_layout.setter('height'))
        scroll_view.add_widget(content_layout)
        layout.add_widget(scroll_view)
    
        # Ay Navigasyonu (Alt kısım)
        bottom_nav = BoxLayout(
            orientation='horizontal',
            size_hint=(0.94, 0.08),
            pos_hint={'x': 0.03, 'y': 0.01},
            spacing=10
        )
        
        # Sol taraf: Ay Navigasyonu
        ay_nav_box = BoxLayout(orientation='horizontal', size_hint=(0.7, 1), spacing=5)
        
        btn_prev_month = RoundedButton(
            text='<',
            size_hint=(0.25, 1),
            background_color=self.primary_color,
            color=self.text_light,
            bold=True,
            font_size='20sp'
        )
        
        self.ay_label = Label(
            text=f"{self.ay_isimleri[self.secili_ay-1]}",
            size_hint=(0.5, 1),
            color=self.text_dark,
            bold=True,
            font_size='18sp'
        )
        
        btn_next_month = RoundedButton(
            text='>',
            size_hint=(0.25, 1),
            background_color=self.primary_color,
            color=self.text_light,
            bold=True,
            font_size='20sp'
        )
        
        def degistir_ay(yon):
            self.secili_ay += yon
            if self.secili_ay > 12:
                self.secili_ay = 1
                self.secili_yil += 1
            elif self.secili_ay < 1:
                self.secili_ay = 12
                self.secili_yil -= 1
            self.ay_label.text = f"{self.ay_isimleri[self.secili_ay-1]}"
            self.ara_kisiler(self.arama_input, self.arama_input.text)
    
        btn_prev_month.bind(on_press=lambda x: degistir_ay(-1))
        btn_next_month.bind(on_press=lambda x: degistir_ay(1))
        
        ay_nav_box.add_widget(btn_prev_month)
        ay_nav_box.add_widget(self.ay_label)
        ay_nav_box.add_widget(btn_next_month)
        
        # Sağ taraf: GERİ butonu
        btn_geri = RoundedButton(
            text='GERİ',
            size_hint=(0.3, 1),
            background_color=self.danger_color,
            color=self.text_light,
            font_size='16sp',
            bold=True
        )
        btn_geri.bind(on_press=self.go_back)
        
        bottom_nav.add_widget(ay_nav_box)
        bottom_nav.add_widget(btn_geri)
        layout.add_widget(bottom_nav)
        
        self.main_layout.add_widget(layout)
        self.ara_kisiler(self.arama_input, "")
#*** 
#**
    def ara_kisiler(self, instance, value):
        # 1. Arayüzü her seferinde temizle
        if not hasattr(self, 'main_layout') or not self.main_layout.children:
            return
        try:
            content_layout = self.main_layout.children[0].children[1].children[0]
            content_layout.clear_widgets()
        except (IndexError, AttributeError):
            return
    
        # 2. Veri dosyasını güvenli bir şekilde oku
        kisi_listesi = []
        if os.path.exists(self.data_file):
            try:
                with open(self.data_file, 'r', encoding='utf-8') as f:
                    kisi_listesi = json.load(f)
                if not isinstance(kisi_listesi, list):
                    kisi_listesi = []
            except Exception:
                kisi_listesi = []
        
        # 3. Kişileri filtrele ve sırala
        arama_terimi = tr_lower(value).strip()
        filtrelenmis_kisiler = [
            kisi for kisi in kisi_listesi
            if arama_terimi in tr_lower(kisi.get('ad_soyad', ''))
            and kisi.get('ad_soyad') != 'ÜCRET_VERISI'
        ]
        
        # Başlıkta borcu biten/devam eden sayılarını hesapla
        borcu_biten_sayisi = 0
        devam_eden_sayisi = 0
        for k in filtrelenmis_kisiler:
            t_odenecek, t_odenen, k_borc = self._hesapla_kisi_bakiyesi(k)
            if int(k_borc) == 0 and t_odenecek > 0:
                borcu_biten_sayisi += 1
            else:
                devam_eden_sayisi += 1

        if hasattr(self, 'ara_title_label'):
            self.ara_title_label.text = f'Kişi Ara ([color=E74C3C]{borcu_biten_sayisi}[/color] / [color=2C3E50]{devam_eden_sayisi}[/color])'
        
        def sinif_grup_anahtari(k):
            sinif = k.get('sinif', '99'); grup = k.get('grup', '99'); ad_soyad = tr_lower(k.get('ad_soyad', ''))
            try: sinif_sayi = int(sinif)
            except ValueError: sinif_sayi = 99
            try: grup_sayi = int(grup)
            except ValueError: grup_sayi = 99
            return (sinif_sayi, sinif, grup_sayi, grup, ad_soyad)
        filtrelenmis_kisiler.sort(key=sinif_grup_anahtari)
    # 4. Her kişi için döngü ve RENK BELİRLEME
        toplam_liste_borcu = 0
        toplam_liste_gelen = 0
        toplam_bugun_gelen = 0
        
        # Bugünün tarihini farklı formatlarda hazırla
        now = datetime.datetime.now()
        bugun_varyasyonlari = [
            now.strftime("%d.%m.%y"),
            now.strftime("%-d.%-m.%y"),
            f"{now.day}.{now.month}.{now.year % 100}"
        ]
        
        for kisi in filtrelenmis_kisiler:
            # Merkezi fonksiyondan kusursuz bakiyeyi al
            toplam_odenecek, toplam_odenen, kalan_borc = self._hesapla_kisi_bakiyesi(kisi)
            
            # --- RENK KURALLARI ---
            if int(kalan_borc) == 0 and toplam_odenecek > 0:
                isim_rengi = self.danger_color  # Kırmızı
            else:
                isim_rengi = self.text_dark     # Siyah
            
            # Güncel ay borcunu hesapla (T.Kalan için)
            aylik_borc, odeme_yapilmadi = self._get_current_month_debt(kisi, secili_ay=self.secili_ay, secili_yil=self.secili_yil)
            toplam_liste_borcu += aylik_borc
            
            # T.Gelen hesaplaması: Bu ay ödenen toplam miktar
            odeme_durumu = kisi.get('odeme_durumu', [])
            if not isinstance(odeme_durumu, list): odeme_durumu = []
            
            # Bu ayın borç kalemlerini belirle (Peşinat veya Taksit)
            bu_ay_borc_kalemleri = set()
            
            # 1. Peşinat bu ay mı?
            if int(kisi.get('pesinat_ay', 1)) == self.secili_ay and int(kisi.get('pesinat_yil', 25)) == self.secili_yil:
                bu_ay_borc_kalemleri.add("peşinat")
            
            # 2. Taksitler bu ay mı?
            b_ay, b_yil = int(kisi.get('taksit_baslangic_ay', 1)), int(kisi.get('taksit_baslangic_yil', 25))
            bt_ay, bt_yil = int(kisi.get('taksit_bitis_ay', 12)), int(kisi.get('taksit_bitis_yil', 25))
            if b_yil == bt_yil: t_sayisi = bt_ay - b_ay + 1
            else: t_sayisi = (12 - b_ay + 1) + (bt_ay) + (bt_yil - b_yil - 1) * 12
            
            temp_ay, temp_yil = b_ay, b_yil
            for i in range(t_sayisi):
                if temp_ay == self.secili_ay and temp_yil == self.secili_yil:
                    bu_ay_borc_kalemleri.add(f"taksit {i+1}")
                temp_ay += 1
                if temp_ay > 12: temp_ay = 1; temp_yil += 1
        
            # 3. Manuel taksitler bu ay mı?
            for o in odeme_durumu:
                if o.get('tip') == 'ana' and not o.get('is_deleted'):
                    try:
                        t_parca = o.get('tarih', '').split('.')
                        if int(t_parca[1]) == self.secili_ay and int(t_parca[2]) == self.secili_yil:
                            bu_ay_borc_kalemleri.add(o.get('aciklama', ''))
                    except: pass
        
            # Ödemeleri topla
            for o in odeme_durumu:
                try:
                    o_tutar = int(float(o.get('odenen', 0)))
                    if o_tutar <= 0: continue
                    
                    # T.Gelen: Sadece bu ayın borç kalemlerine yapılan ödemeleri say
                    if o.get('tip') != 'ana' and o.get('aciklama') in bu_ay_borc_kalemleri:
                        toplam_liste_gelen += o_tutar
                    
                    # B.Gelen: Sadece bugünün tarihine ait ödemeler (tüm aylardan olabilir)
                    if o.get('tarih', '') in bugun_varyasyonlari:
                        toplam_bugun_gelen += o_tutar
                except: pass
            
            # O ay borcu ödeyenlerin tutarı YEŞİL, ödemeyenlerin KIRMIZI
            borc_rengi = self.danger_color if odeme_yapilmadi else self.success_color
        
            # 5. Arayüz Satırını Oluştur
            row_layout = FloatLayout(size_hint_y=None, height=100)
            ad_soyad = kisi.get('ad_soyad', 'Bilinmiyor')
            sinif_grup = f"{kisi.get('sinif', '')}/{kisi.get('grup', '')}"
            
            kisi_label = Label(
                text=f"{ad_soyad}",
                size_hint=(0.35, 0.6), pos_hint={'x': 0.15, 'y': 0.20},
                color=isim_rengi,
                font_size='14sp', halign='left', valign='middle'
            )
            kisi_label.bind(size=kisi_label.setter('text_size'))
            
            sinif_label = Label(
                text=f"{sinif_grup}",
                size_hint=(0.15, 0.6), pos_hint={'x': 0.50, 'y': 0.20},
                color=isim_rengi,
                font_size='14sp', halign='left', valign='middle'
            )
            sinif_label.bind(size=sinif_label.setter('text_size'))
            row_layout.add_widget(sinif_label)
        
            def make_handlers(kisi_kopya):
                def on_touch_down(instance, touch):
                    if instance.collide_point(*touch.pos):
                        self.edit_person_popup_from_ara(kisi_kopya)
                        return True
                    return False
                def on_touch_up(instance, touch):
                    return False
                return on_touch_down, on_touch_up
        
            on_down, on_up = make_handlers(kisi)
            kisi_label.bind(on_touch_down=on_down, on_touch_up=on_up)
            row_layout.add_widget(kisi_label)
        
            borc_metni = f"{aylik_borc} ₺"
            btn_borc = RoundedButton(
                text=borc_metni, size_hint=(0.25, 0.6), pos_hint={'x': 0.65, 'y': 0.20},
                background_color=(0,0,0,0), # Şeffaf arka plan
                color=borc_rengi, font_size='16sp', bold=True
            )
            btn_borc.bind(on_press=lambda btn, k=kisi: self.kisi_secildi(k))
            row_layout.add_widget(btn_borc)
        
            ayirac_ekle(row_layout)
            content_layout.add_widget(row_layout)
        
        # 6. Listenin en altına TOPLAM TUTAR ekle
        if filtrelenmis_kisiler:
            total_row = BoxLayout(orientation='vertical', size_hint_y=None, height=160, padding=[0, 10, 0, 10], spacing=20)
            
            bg_label = Label(
                text=f"B.Gelen: {int(toplam_bugun_gelen)} ₺",
                size_hint_y=None, height=40,
                color=self.success_color,
                font_size='16sp', bold=True, halign='center', valign='middle'
            )
            bg_label.bind(size=bg_label.setter('text_size'))
            total_row.add_widget(bg_label)
        
            total_label = Label(
                text=f"T.Gelen: {int(toplam_liste_gelen)} ₺  • T.Kalan: {int(toplam_liste_borcu)} ₺",
                size_hint_y=None, height=50,
                color=self.danger_color if toplam_liste_borcu > 0 else self.success_color,
                font_size='18sp', bold=True, halign='center', valign='middle'
            )
            total_label.bind(size=total_label.setter('text_size'))
            total_row.add_widget(total_label)
            content_layout.add_widget(total_row)
#***
    def show_delete_confirmation_popup_for_ara(self, kisi_verisi):
        ad_soyad = kisi_verisi.get('ad_soyad', 'Bilinmiyor')
        sinif = kisi_verisi.get('sinif', '')
        grup = kisi_verisi.get('grup', '')
        content = BoxLayout(orientation='vertical', padding=12, spacing=62)
        title = Label(text=f"{ad_soyad} ({sinif}/{grup}) \nkişisini SİL!!!?", size_hint_y=None, height=100)
        content.add_widget(title)
        btn_yes = RoundedButton(text='Evet', size_hint_y=None, height=120, background_color=self.danger_color)
        btn_no = RoundedButton(text='Vazgeç', size_hint_y=None, height=120, background_color=get_color_from_hex('#999999'))
        content.add_widget(btn_yes)
        content.add_widget(btn_no)
        popup = Popup(title='Kişiyi Sil', content=content, size_hint=(0.8, 0.5), auto_dismiss=False)
        def on_yes(instance):
            self.delete_person(ad_soyad, sinif, grup)
            popup.dismiss()
            info_popup = Popup(title='Başarılı', content=Label(text='Kişi tamamen silindi.'), size_hint=(0.6, 0.3))
            info_popup.open()
            Clock.schedule_once(lambda dt: self.ara_kisiler(self.arama_input, self.arama_input.text), 0.3)
        def on_no(instance):
            popup.dismiss()
        btn_yes.bind(on_press=on_yes)
        btn_no.bind(on_press=on_no)
        popup.open()
    
    def edit_person_popup_from_ara(self, kisi_verisi):
        content = BoxLayout(orientation='vertical', padding=15, spacing=30)
        title = Label(
            text=f"{kisi_verisi.get('ad_soyad', 'Bilinmiyor')} - Bilgileri Düzenle",
            size_hint_y=None, height=50, font_size='18sp', bold=True, color=(1,1,0.4,1),
        )
        content.add_widget(title)
    
        input_ad_soyad = TextInput(text=str(kisi_verisi.get('ad_soyad', '')), hint_text='Ad Soyad', font_size='30sp', multiline=False, size_hint_y=None, height=160, padding=[10, 20, 10, 10])
        content.add_widget(Label(text='Ad Soyad:', size_hint_y=None, height=35, font_size='15sp'))
        content.add_widget(input_ad_soyad)
    
        row1 = BoxLayout(size_hint_y=None, height=150, spacing=10)
        col1 = BoxLayout(orientation='vertical', spacing=25)
        col1.add_widget(Label(text='Sınıf:', size_hint_y=None, height=30, font_size='15sp'))
        input_sinif = RoundedSpinner(text=str(kisi_verisi.get('sinif', '5')), values=['5', '6', '7', '8', '9', '10', '11', '12', 'M1', 'M2', 'M3', 'M4', 'MT', 'G1', 'G2', 'G3', 'GT'], font_size='16sp', size_hint_y=None, height=70)
        col1.add_widget(input_sinif)
        
        col2 = BoxLayout(orientation='vertical', spacing=25)
        col2.add_widget(Label(text='Grup:', size_hint_y=None, height=30, font_size='15sp'))
        input_grup = RoundedSpinner(text=str(kisi_verisi.get('grup', '1')), values=['1', '2', '3', '4', '5', '6'], font_size='16sp', size_hint_y=None, height=70)
        col2.add_widget(input_grup)
        row1.add_widget(col1)
        row1.add_widget(col2)
        content.add_widget(row1)

        row2 = BoxLayout(size_hint_y=None, height=150, spacing=10)
        col3 = BoxLayout(orientation='vertical', spacing=25)
        col3.add_widget(Label(text='Mod:', size_hint_y=None, height=30, font_size='15sp'))
        input_mod = RoundedSpinner(text=str(kisi_verisi.get('mod', 'standart')), values=['standart', 'performans', 'elite', 'tüm koç'], font_size='16sp', size_hint_y=None, height=70)
        col3.add_widget(input_mod)
        
        col4 = BoxLayout(orientation='vertical', spacing=25)
        col4.add_widget(Label(text='Başlama:', size_hint_y=None, height=30, font_size='15sp'))
        input_baslama = RoundedSpinner(text=str(kisi_verisi.get('baslama', 'N')), values=['6', '7', 'N'], font_size='16sp', size_hint_y=None, height=70)
        col4.add_widget(input_baslama)
        row2.add_widget(col3)
        row2.add_widget(col4)
        content.add_widget(row2)   
        button_layout = BoxLayout(size_hint_y=None, height=120, spacing=10)
        btn_kaydet = RoundedButton(text='✅ Kaydet', size_hint_x=0.33, background_color=self.success_color, color=self.text_light)
        btn_sil_menu = RoundedButton(text='🗑 Sil', size_hint_x=0.33, background_color=self.danger_color, color=self.text_light)
        btn_iptal = RoundedButton(text='❌ İptal', size_hint_x=0.33, background_color=get_color_from_hex('#999999'), color=self.text_light)
        button_layout.add_widget(btn_kaydet)
        button_layout.add_widget(btn_sil_menu)
        button_layout.add_widget(btn_iptal)
        content.add_widget(button_layout)
        
        def on_sil_menu_press(instance):
            popup.dismiss()
            self.show_delete_confirmation_popup_for_ara(kisi_verisi)
        btn_sil_menu.bind(on_press=on_sil_menu_press)
    
        popup = Popup(title='✏ Kişi Düzenle', content=content, size_hint=(0.85, 0.5), auto_dismiss=False)
    
        def kaydet_degisiklikler(instance):
            try:
                if os.path.exists(self.data_file):
                    with open(self.data_file, 'r', encoding='utf-8') as f:
                        data_list = json.load(f)
                        if not isinstance(data_list, list): data_list = []
                else: data_list = []
    
                for i, kisi in enumerate(data_list):
                    if (kisi.get('ad_soyad') == kisi_verisi.get('ad_soyad') and
                        kisi.get('sinif') == kisi_verisi.get('sinif') and
                        kisi.get('grup') == kisi_verisi.get('grup')):
                        data_list[i]['ad_soyad'] = input_ad_soyad.text.strip()
                        data_list[i]['sinif'] = input_sinif.text
                        data_list[i]['grup'] = input_grup.text
                        data_list[i]['mod'] = input_mod.text
                        data_list[i]['baslama'] = input_baslama.text
                        break
                else: raise ValueError("Kişi bulunamadı!")
    
                with open(self.data_file, 'w', encoding='utf-8') as f:
                    json.dump(data_list, f, ensure_ascii=False, indent=4)
    
                popup.dismiss()
                self.ara_kisiler(self.arama_input, self.arama_input.text)
                Popup(title='✅ Başarılı', content=Label(text='Kişi bilgileri güncellendi.'), size_hint=(0.6, 0.3)).open()
            except Exception as e:
                Popup(title='❌ Hata', content=Label(text=f"Güncelleme hatası: {e}"), size_hint=(0.7, 0.4)).open()
    
        def iptal_degisiklikler(instance):
            popup.dismiss()
    
        btn_kaydet.bind(on_press=kaydet_degisiklikler)
        btn_iptal.bind(on_press=iptal_degisiklikler)
        popup.open()
    
    def kisi_secildi(self, kisi_verisi):
        found_kisi = None
        if hasattr(self, 'kisi_listesi'):
            for k in self.kisi_listesi:
                if k.get('ad_soyad') == kisi_verisi.get('ad_soyad') and \
                   k.get('sinif') == kisi_verisi.get('sinif') and \
                   k.get('grup') == kisi_verisi.get('grup'):
                    found_kisi = k
                    break
        
        if found_kisi:
            self.secilen_kisi = found_kisi
        else:
            self.secilen_kisi = kisi_verisi
            
        self.main_layout.clear_widgets()
        self.create_odeme_girisi_screen()
#**
    def create_odeme_girisi_screen(self):
        layout = FloatLayout()
        title_label = Label(
            text='ÖDEME',
            size_hint=(0.8, 0.06),
            pos_hint={'x': 0.1, 'top': 0.99},
            color=self.text_dark,
            bold=True,
            font_size='16sp',
            halign='center'
        )
        layout.add_widget(title_label)
        
        ad_soyad_sinif_grup_label = Button(
            text=f"{self.secilen_kisi.get('ad_soyad', 'Bilinmiyor')} | {self.secilen_kisi.get('sinif', '')}/{self.secilen_kisi.get('grup', '')}",
            size_hint=(0.92, 0.06),
            pos_hint={'x': 0.05, 'y': 0.90},
            color=self.text_dark,
            background_color=(0,0,0,0),
            font_size='16sp',
            halign='left',
            valign='middle'
        )
        ad_soyad_sinif_grup_label.bind(on_press=lambda btn: self.edit_person_popup_from_ara(self.secilen_kisi))
        layout.add_widget(ad_soyad_sinif_grup_label) 
        headers = ['Tarih', 'İzah', 'Ödenen', 'Ö.cek', 'Kalan']
        x_positions = [0.05, 0.23, 0.45, 0.61, 0.77]
        widths = [0.18, 0.22, 0.16, 0.16, 0.18]
        for i, header in enumerate(headers):
            label = Label(
                text=header,
                size_hint=(widths[i], 0.05),
                pos_hint={'x': x_positions[i], 'y': 0.85},
                color=self.text_dark,
                font_size='14sp',
                bold=True,
                halign='center'
            )
            layout.add_widget(label)
            
        scroll_view = ScrollView(size_hint=(1, 0.7), pos_hint={'x': 0, 'y': 0.15})
        content_layout = BoxLayout(orientation='vertical', size_hint_y=None, spacing=5)
        content_layout.bind(minimum_height=content_layout.setter('height'))
        scroll_view.add_widget(content_layout)
        layout.add_widget(scroll_view)
        
        toplam_odenen = 0
        toplam_odenecek = 0
        
        try:
            odeme_durumu = self.secilen_kisi.get('odeme_durumu', [])
            if not isinstance(odeme_durumu, list):
                odeme_durumu = []
    
            # --- PEŞİNAT ---
            p_gun = self.secilen_kisi.get('pesinat_gun', 1)
            p_ay = self.secilen_kisi.get('pesinat_ay', 1)
            p_yil = self.secilen_kisi.get('pesinat_yil', 25)
            pesinat_tarih = f"{p_gun}.{p_ay}.{p_yil}"
            pesinat_aciklama = "peşinat"
            
            pesinat_tutar = 0
            try:
                if 'pesinat_tutar' in self.secilen_kisi:
                    pesinat_tutar = int(float(self.secilen_kisi['pesinat_tutar']))
                elif 'pesinat' in self.secilen_kisi:
                    pesinat_tutar = int(float(self.secilen_kisi['pesinat']))
            except:
                pesinat_tutar = 0
            
            toplam_odenen_pesinat = 0
            for o in odeme_durumu:
                if o.get('aciklama') == "peşinat":
                    try:
                        toplam_odenen_pesinat += int(float(o.get('odenen', 0)))
                    except:
                        pass
            
            gercek_pesinat_tutar = pesinat_tutar
            for o in odeme_durumu:
                if o.get('aciklama') == "peşinat" and o.get('tarih') == pesinat_tarih and o.get('tip') == 'ana':
                    gercek_pesinat_tutar = int(float(o.get('orijinal_tutar', pesinat_tutar)))
                    break
    
            toplam_odenecek += gercek_pesinat_tutar
            toplam_odenen += toplam_odenen_pesinat
            
            row_layout = FloatLayout(size_hint_y=None, height=90)
            self.create_odeme_row(row_layout, pesinat_tarih, "peşinat", "0", str(gercek_pesinat_tutar), str(gercek_pesinat_tutar - toplam_odenen_pesinat), 0, None)
            ayirac_ekle(row_layout)
            content_layout.add_widget(row_layout)
    
            for odeme in odeme_durumu:
                if odeme.get('aciklama') == pesinat_aciklama and int(float(odeme.get('odenen', 0))) > 0:
                    row_layout_alt = FloatLayout(size_hint_y=None, height=70)
                    self.create_odeme_alt_satir(
                        row_layout_alt, odeme['tarih'], odeme['aciklama'],
                        str(int(float(odeme['odenen']))), "0", "0", 0, odeme
                    )
                    ayirac_kaldir(row_layout)
                    ayirac_ekle(row_layout_alt)
                    content_layout.add_widget(row_layout_alt)

            # --- TAKSİTLER ---
            taksit_listesi = []
            
            islenen_aciklamalar = set()
            for o in odeme_durumu:
                if o.get('tip') == 'ana' and o.get('aciklama', '').startswith('taksit'):
                    if not o.get('is_deleted'):
                        taksit_listesi.append({
                            'tarih': o.get('tarih'),
                            'aciklama': o.get('aciklama'),
                            'tutar': int(float(o.get('orijinal_tutar', 0)))
                        })
                    islenen_aciklamalar.add(o.get('aciklama'))
        
            b_ay = int(self.secilen_kisi.get('taksit_baslangic_ay', 1))
            b_yil = int(self.secilen_kisi.get('taksit_baslangic_yil', 25))
            bt_ay = int(self.secilen_kisi.get('taksit_bitis_ay', 12))
            bt_yil = int(self.secilen_kisi.get('taksit_bitis_yil', 25))
            t_gun = int(self.secilen_kisi.get('taksit_gun', 1))
            
            t_tutar = 0
            try:
                t_tutar = int(float(self.secilen_kisi.get('taksitleme_tutari', 0)))
                if t_tutar == 0:
                    t_tutar = int(float(self.secilen_kisi.get('hesaplanan_tutar', 0)))
            except: t_tutar = 0
            
            if b_yil == bt_yil: t_sayisi = bt_ay - b_ay + 1
            else: t_sayisi = (12 - b_ay + 1) + (bt_ay) + (bt_yil - b_yil - 1) * 12
            
            curr_ay, curr_yil = b_ay, b_yil
            for i in range(t_sayisi):
                aciklama_str = f"taksit {i+1}"
                if aciklama_str not in islenen_aciklamalar:
                    tarih_str = f"{t_gun:02d}.{curr_ay:02d}.{curr_yil:02d}"
                    taksit_listesi.append({
                        'tarih': tarih_str,
                        'aciklama': aciklama_str,
                        'tutar': t_tutar
                    })
                
                curr_ay += 1
                if curr_ay > 12:
                    curr_ay = 1
                    curr_yil += 1
        
            def tarih_sirala(x):
                try:
                    p = x['tarih'].split('.')
                    gun = p[0].zfill(2)
                    ay = p[1].zfill(2)
                    yil = p[2]
                    if len(yil) == 2: yil = "20" + yil
                    taksit_no = 0
                    if 'taksit' in x['aciklama']:
                        try: taksit_no = int(x['aciklama'].split(' ')[1])
                        except: taksit_no = 999
                    return (yil, ay, gun, taksit_no)
                except: return ("9999", "99", "99", 999)
            
            taksit_listesi.sort(key=tarih_sirala)
        
            for t in taksit_listesi:
                tarih_str = t['tarih']
                aciklama_str = t['aciklama']
                gercek_t_tutar = t['tutar']
                
                t_odenen = 0
                for o in odeme_durumu:
                    if o.get('aciklama') == aciklama_str:
                        try: t_odenen += int(float(o.get('odenen', 0)))
                        except: pass
                
                toplam_odenecek += gercek_t_tutar
                toplam_odenen += t_odenen
                
                row_layout = FloatLayout(size_hint_y=None, height=90)
                self.create_odeme_row(row_layout, tarih_str, aciklama_str, "0", str(gercek_t_tutar), str(gercek_t_tutar - t_odenen), 0, None)
                ayirac_ekle(row_layout)
                content_layout.add_widget(row_layout)
                
                for o in odeme_durumu:
                    if o.get('aciklama') == aciklama_str and int(float(o.get('odenen', 0))) > 0:
                        row_layout_alt = FloatLayout(size_hint_y=None, height=70)
                        self.create_odeme_alt_satir(
                            row_layout_alt, o['tarih'], o['aciklama'],
                            str(int(float(o['odenen']))), "0", "0", 0, o
                        )
                        ayirac_kaldir(row_layout)
                        ayirac_ekle(row_layout_alt)
                        content_layout.add_widget(row_layout_alt)
        except Exception as e:
            error_label = Label(
                text=f"Hata: {str(e)}",
                size_hint=(1, 0.1),
                pos_hint={'x': 0, 'y': 0.5},
                color=self.danger_color,
                font_size='16sp',
                halign='center'
            )
            content_layout.add_widget(error_label)
            
        toplam_kalan = toplam_odenecek - toplam_odenen
        
        toplam_label = Label(
            text='TOPLAM',
            size_hint=(0.18, 0.05),
            pos_hint={'x': 0.05, 'y': 0.11},
            color=self.text_dark,
            font_size='16sp',
            bold=True,
            halign='center'
        )
        layout.add_widget(toplam_label)
        
        toplam_odenen_label = Label(
            text=str(int(toplam_odenen)),
            size_hint=(0.16, 0.05),
            pos_hint={'x': 0.42, 'y': 0.11},
            color=self.success_color,
            font_size='16sp',
            bold=True,
            halign='center'
        )
        layout.add_widget(toplam_odenen_label)
        
        toplam_odenecek_label = Label(
            text=str(int(toplam_odenecek)),
            size_hint=(0.16, 0.05),
            pos_hint={'x': 0.60, 'y': 0.11},
            color=self.danger_color,
            font_size='16sp',
            bold=True,
            halign='center'
        )
        layout.add_widget(toplam_odenecek_label)
        
        toplam_kalan_label = Label(
            text=str(int(toplam_kalan)),
            size_hint=(0.18, 0.05),
            pos_hint={'x': 0.77, 'y': 0.11},
            color=self.warning_color,
            font_size='16sp',
            bold=True,
            halign='center'
        )
        layout.add_widget(toplam_kalan_label)
    
        btn_geri = RoundedButton(
            text='GERİ',
            size_hint=(0.27, 0.07),
            pos_hint={'x': 0.69, 'y': 0.01},
            background_color=self.danger_color,
            color=self.text_light,
            font_size='16sp',
            bold=True
        )
        btn_geri.bind(on_press=self.go_back_to_ara_sonuclari)
        layout.add_widget(btn_geri)
    
        btn_taksit_ekle = RoundedButton(
            text='TAKSİT EKLE',
            size_hint=(0.36, 0.07),
            pos_hint={'x': 0.30, 'y': 0.01},
            background_color=self.success_color,
            color=self.text_light,
            font_size='16sp',
            bold=True
        )
        btn_taksit_ekle.bind(on_press=self.taksit_ekle_popup)
        layout.add_widget(btn_taksit_ekle)
    
        btn_kaydet_foto = RoundedButton(
            text='TÜMÜNÜ\nKAYDET',
            size_hint=(0.20, 0.07),
            pos_hint={'right': 0.98, 'top': 0.99},
            background_color=self.success_color,
            color=self.text_light,
            font_size='12sp',
            bold=True,
            halign='center'
        )
        def capture_all(instance):
            self.capture_scroll_content(content_layout, title_label.text, toplam_odenen, toplam_odenecek, toplam_kalan)
    
        btn_kaydet_foto.bind(on_press=capture_all)
        layout.add_widget(btn_kaydet_foto)
    
        self.main_layout.add_widget(layout)
#***  
    def taksit_ekle_popup(self, instance):
        content = BoxLayout(orientation='vertical', padding=20, spacing=10)
        title = Label(text="Yeni Taksit Ekle", size_hint_y=None, height=90, font_size='16sp', bold=True)
        content.add_widget(title)
    
        tarih_layout = BoxLayout(size_hint_y=None, height=90, spacing=5)
        bugun = datetime.datetime.now()
        gun_spinner = RoundedSpinner(text=f"{bugun.day:02d}", values=[f"{i:02d}" for i in range(1, 32)], size_hint_x=0.3)
        ay_spinner = RoundedSpinner(text=f"{bugun.month:02d}", values=[f"{i:02d}" for i in range(1, 13)], size_hint_x=0.3)
        yil_spinner = RoundedSpinner(text=f"{bugun.year % 100:02d}", values=[f"{i:02d}" for i in range(25, 35)], size_hint_x=0.4)
        tarih_layout.add_widget(gun_spinner)
        tarih_layout.add_widget(ay_spinner)
        tarih_layout.add_widget(yil_spinner)
        content.add_widget(Label(text="Tarih (G/A/Y):", size_hint_y=None, height=90))
        content.add_widget(tarih_layout)
    
        input_tutar = TextInput(
            multiline=False,
            input_type='number',
            hint_text="Taksit Tutarı",
            font_size='20sp',
            size_hint_y=None,
            height=120
        )
        content.add_widget(Label(text="Tutar:", size_hint_y=None, height=90))
        content.add_widget(input_tutar)
    
        button_layout = BoxLayout(size_hint_y=None, height=150, spacing=10)
        btn_onay = RoundedButton(text='Onayla', size_hint_x=0.5)
        btn_vazgec = RoundedButton(text='Vazgeç', size_hint_x=0.5, background_color=self.danger_color)
        button_layout.add_widget(btn_onay)
        button_layout.add_widget(btn_vazgec)
        content.add_widget(button_layout)
    
        popup = Popup(title='Taksit Ekle', content=content, size_hint=(0.8, 0.6), auto_dismiss=False)
    
        def onayla_taksit(instance):
            try:
                tutar = int(input_tutar.text or 0)
                if tutar <= 0:
                    raise ValueError("Tutar 0'dan büyük olmalıdır!")
                
                tarih = f"{gun_spinner.text}.{ay_spinner.text}.{yil_spinner.text}"
                
                odeme_durumu = self.secilen_kisi.get('odeme_durumu', [])
                if not isinstance(odeme_durumu, list):
                    odeme_durumu = []
                
                taksit_sayisi = 0
                for o in odeme_durumu:
                    if o.get('aciklama', '').startswith('taksit'):
                        try:
                            num = int(o.get('aciklama').split(' ')[1])
                            if num > taksit_sayisi:
                                taksit_sayisi = num
                        except:
                            pass
                
                yeni_aciklama = f"taksit {taksit_sayisi + 1}"
                
                yeni_ana_kayit = {
                    "id": datetime.datetime.now().strftime("%Y%m%d%H%M%S%f"),
                    "tarih": tarih,
                    "aciklama": yeni_aciklama,
                    "orijinal_tutar": tutar,
                    "tip": "ana",
                    "tarih_kaydi": datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                }
                
                odeme_durumu.append(yeni_ana_kayit)
                
                self.secilen_kisi['odeme_durumu'] = odeme_durumu
                self.kaydet_odeme(None)
                popup.dismiss()
                
                self.main_layout.clear_widgets()
                self.create_odeme_girisi_screen()
                
                success_popup = Popup(title='Başarılı', content=Label(text='Taksit başarıyla eklendi.'), size_hint=(0.6, 0.3))
                success_popup.open()
                
            except Exception as e:
                error_popup = Popup(title='Hata', content=Label(text=str(e)), size_hint=(0.6, 0.3))
                error_popup.open()
    
        def vazgec_taksit(instance):
            popup.dismiss()
    
        btn_onay.bind(on_press=onayla_taksit)
        btn_vazgec.bind(on_press=vazgec_taksit)
        popup.open()

    def create_odeme_row(self, layout, tarih, aciklama, odenen, odenecek, kalan, y_pos, odeme_verisi, alt_cizgili=False):
        try:
            if int(float(odenecek)) == 0 and int(float(kalan)) == 0:
                if aciklama == "peşinat":
                    odenecek = str(int(float(self.secilen_kisi.get('pesinat_tutar', 0))))
                else:
                    _fb_tutar = int(float(self.secilen_kisi.get('taksitleme_tutari', 0)))
                    if _fb_tutar == 0:
                        _fb_tutar = int(float(self.secilen_kisi.get('hesaplanan_tutar', 0)))
                    odenecek = str(_fb_tutar)
                kalan = odenecek
    
            is_odenmemis = (int(float(odenen)) == 0)
        except:
            is_odenmemis = True
        text_color = self.text_dark if is_odenmemis else get_color_from_hex('#666666')
        bold_flag = True if is_odenmemis else False
        tarih_text = f"[u]{tarih}[/u]" if alt_cizgili else tarih
        aciklama_text = f"[u]{aciklama}[/u]" if alt_cizgili else aciklama
    
        tarih_label = Label(
            text=tarih_text,
            size_hint=(0.18, 1),
            pos_hint={'x': 0.05, 'y': 0},
            color=text_color,
            font_size='14sp',
            halign='center',
            bold=bold_flag,
            markup=True
        )
        layout.add_widget(tarih_label)
        aciklama_label = Label(
            text=aciklama_text,
            size_hint=(0.22, 1),
            pos_hint={'x': 0.23, 'y': 0},
            color=text_color,
            font_size='14sp',
            halign='center',
            bold=bold_flag,
            markup=True
        )
        layout.add_widget(aciklama_label)
        
        def on_aciklama_touch_down(instance, touch):
            if instance.collide_point(*touch.pos):
                if aciklama == "peşinat":
                    top_tutar = int(self.secilen_kisi.get('pesinat_tutar', 0))
                else:
                    top_tutar = int(float(self.secilen_kisi.get('taksitleme_tutari', 0)))
                    if top_tutar == 0:
                        top_tutar = int(float(self.secilen_kisi.get('hesaplanan_tutar', 0)))
                self.odeme_girisi_yap(aciklama, tarih, top_tutar, odenen_label, odenecek_label, kalan_label, tarih_label)
                return True
            return False
        aciklama_label.bind(on_touch_down=on_aciklama_touch_down)
        odenen_label = Label(
            text=odenen,
            size_hint=(0.16, 1),
            pos_hint={'x': 0.45, 'y': 0},
            color=self.success_color,
            font_size='14sp',
            halign='center',
            bold=bold_flag
        )
        layout.add_widget(odenen_label)
        odenecek_label = Label(
            text=odenecek,
            size_hint=(0.16, 1),
            pos_hint={'x': 0.61, 'y': 0},
            color=self.danger_color,
            font_size='14sp',
            halign='center',
            bold=bold_flag
        )
        layout.add_widget(odenecek_label)
        kalan_label = Label(
            text=kalan,
            size_hint=(0.18, 1),
            pos_hint={'x': 0.77, 'y': 0},
            color=self.warning_color,
            font_size='14sp',
            bold=True,
            halign='center'
        )
        layout.add_widget(kalan_label)
    
        def on_odenecek_touch_down(instance, touch):
            if instance.collide_point(*touch.pos):
                self.duzelt_tek_satir_tutari(aciklama, tarih)
                return True
            return False
        odenecek_label.bind(on_touch_down=on_odenecek_touch_down)
    
    def create_odeme_alt_satir(self, layout, tarih, aciklama, odenen, odenecek, kalan, y_pos, odeme_verisi):
        tarih_label = Label(
            text=tarih,
            size_hint=(0.18, 1),
            pos_hint={'x': 0.05, 'y': 0},
            color=get_color_from_hex('#666666'),
            font_size='13sp',
            halign='center'
        )
        layout.add_widget(tarih_label)
        aciklama_label = Label(
            text=aciklama,
            size_hint=(0.22, 1),
            pos_hint={'x': 0.23, 'y': 0},
            color=get_color_from_hex('#666666'),
            font_size='13sp',
            halign='center'
        )
        layout.add_widget(aciklama_label)
        
        def on_alt_aciklama_touch_down(instance, touch):
            if instance.collide_point(*touch.pos):
                self.show_edit_delete_popup(
                    aciklama, tarih, int(odenen), int(odenecek),
                    odenen_label, odenecek_label, kalan_label, tarih_label,
                    odeme_verisi.get('id')
                )
                return True
            return False
        aciklama_label.bind(on_touch_down=on_alt_aciklama_touch_down)
        odenen_label = Label(
            text=odenen,
            size_hint=(0.16, 1),
            pos_hint={'x': 0.45, 'y': 0},
            color=self.success_color,
            font_size='13sp',
            halign='center'
        )
        layout.add_widget(odenen_label)
        odenecek_label = Label(
            text=odenecek,
            size_hint=(0.16, 1),
            pos_hint={'x': 0.61, 'y': 0},
            color=get_color_from_hex('#999999'),
            font_size='13sp',
            halign='center'
        )
        layout.add_widget(odenecek_label)
        kalan_label = Label(
            text=kalan,
            size_hint=(0.18, 1),
            pos_hint={'x': 0.77, 'y': 0},
            color=self.warning_color,
            font_size='13sp',
            bold=True,
            halign='center'
        )
        layout.add_widget(kalan_label)
    
    def odeme_girisi_yap(self, aciklama, tarih, maksimum_tutar, odenen_label_widget, odenecek_label_widget, kalan_label_widget, tarih_label_widget):
        content = BoxLayout(orientation='vertical', padding=20, spacing=8)
        title = Label(text=f"Ödeme Gir ({aciklama})", size_hint_y=None, height=60, font_size='16sp', bold=True)
        content.add_widget(title)
    
        tarih_layout = BoxLayout(size_hint_y=None, height=80, spacing=5)
        bugun = datetime.datetime.now()
        gun_spinner = RoundedSpinner(text=f"{bugun.day:02d}", values=[f"{i:02d}" for i in range(1,32)], size_hint_x=0.3)
        ay_spinner = RoundedSpinner(text=f"{bugun.month:02d}", values=[f"{i:02d}" for i in range(1,13)], size_hint_x=0.3)
        yil_spinner = RoundedSpinner(text=f"{bugun.year % 100:02d}", values=[f"{i:02d}" for i in range(25,33)], size_hint_x=0.4)
        tarih_layout.add_widget(gun_spinner)
        tarih_layout.add_widget(ay_spinner)
        tarih_layout.add_widget(yil_spinner)
        content.add_widget(Label(text="Tarih (G/A/Y):", size_hint_y=None, height=60))
        content.add_widget(tarih_layout)
    
        input_tutar = TextInput(
            multiline=False,
            input_type='number',
            hint_text="Tutar (negatif olmaz)",
            font_size='56sp'
        )
        content.add_widget(input_tutar)
    
        button_layout = BoxLayout(orientation='horizontal', size_hint_y=None, height=90, spacing=5)
        btn_kaydet_popup = RoundedButton(text='Kaydet', size_hint_x=0.5)
        btn_iptal_popup = RoundedButton(text='İptal', size_hint_x=0.5, background_color=self.danger_color)
        button_layout.add_widget(btn_kaydet_popup)
        button_layout.add_widget(btn_iptal_popup)
        content.add_widget(button_layout)
    
        popup = Popup(title='Ödeme Al', content=content, size_hint=(0.8, 0.45), auto_dismiss=False)
    
        def kaydet_popup(instance):
            try:
                girilen_tutar = int(input_tutar.text or 0)
                if girilen_tutar < 0:
                    raise ValueError("Tutar negatif olamaz!")
                girilen_tarih = f"{gun_spinner.text}.{ay_spinner.text}.{yil_spinner.text}"
    
                yeni_odeme = {
                    "id": datetime.datetime.now().strftime("%Y%m%d%H%M%S%f"),
                    "tarih": girilen_tarih,
                    "aciklama": aciklama,
                    "odenen": girilen_tutar,
                    "tarih_kaydi": datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                }
                eski_odemeler = self.secilen_kisi.get('odeme_durumu', [])
                if not isinstance(eski_odemeler, list):
                    eski_odemeler = []
                yeni_odemeler = eski_odemeler + [yeni_odeme]
                self.secilen_kisi['odeme_durumu'] = yeni_odemeler
    
                popup.dismiss()
                self.main_layout.clear_widgets()
                self.create_odeme_girisi_screen()
                self.kaydet_odeme(None)
    
                popup_bilgi = Popup(
                    title='Başarılı',
                    content=Label(text=f'{girilen_tutar} ₺, {girilen_tarih} tarihinde ödendi.'),
                    size_hint=(0.6, 0.3)
                )
                popup_bilgi.open()
            except Exception as e:
                popup_hata = Popup(title='Hata', content=Label(text=str(e)), size_hint=(0.6, 0.3))
                popup_hata.open()
    
        def iptal_popup(instance):
            popup.dismiss()
    
        btn_kaydet_popup.bind(on_press=kaydet_popup)
        btn_iptal_popup.bind(on_press=iptal_popup)
        popup.open()
#*
    def show_edit_delete_popup(self, aciklama, tarih, mevcut_odenen, mevcut_odenecek, odenen_label_widget, odenecek_label_widget, kalan_label_widget, tarih_label_widget, odeme_id):
        orijinal_tutar = None
        for odeme in self.secilen_kisi.get('odeme_durumu', []):
            if odeme.get('aciklama') == aciklama and odeme.get('tarih') == tarih and odeme.get('tip') == 'ana':
                orijinal_tutar = odeme.get('orijinal_tutar')
                break
        if orijinal_tutar is None:
            if aciklama == "peşinat":
                orijinal_tutar = int(self.secilen_kisi.get('pesinat_tutar', 0))
            else:
                orijinal_tutar = int(float(self.secilen_kisi.get('taksitleme_tutari', 0)))
                if orijinal_tutar == 0:
                    orijinal_tutar = int(float(self.secilen_kisi.get('hesaplanan_tutar', 0)))
    
        content = BoxLayout(orientation='vertical', padding=10, spacing=10)
        title = Label(text=f"{aciklama} Düzenle/Sil", size_hint_y=None, height=80, font_size='16sp', bold=True)
        content.add_widget(title)
    
        tarih_layout = BoxLayout(size_hint_y=None, height=40, spacing=5)
        try:
            gun, ay, yil = tarih.split('.')
            gun = gun.zfill(2)
            ay = ay.zfill(2)
            yil = yil.zfill(2)
        except:
            gun, ay, yil = "01", "01", "25"
        gun_spinner = RoundedSpinner(text=gun, values=[f"{i:02d}" for i in range(1,32)], size_hint_x=0.3)
        ay_spinner = RoundedSpinner(text=ay, values=[f"{i:02d}" for i in range(1,13)], size_hint_x=0.3)
        yil_spinner = RoundedSpinner(text=yil, values=[f"{i:02d}" for i in range(25,33)], size_hint_x=0.4)
        tarih_layout.add_widget(gun_spinner)
        tarih_layout.add_widget(ay_spinner)
        tarih_layout.add_widget(yil_spinner)
        content.add_widget(Label(text="Tarih (G/A/Y):", size_hint_y=None, height=30))
        content.add_widget(tarih_layout)
    
        content.add_widget(Label(text="Açıklama:", size_hint_y=None, height=60, font_size='14sp'))
        aciklama_input = TextInput(text=aciklama, multiline=False, hint_text="taksit 1 / peşinat", font_size='16sp')
        content.add_widget(aciklama_input)
    
        content.add_widget(Label(text="Ödenen Tutar:", size_hint_y=None, height=60, font_size='14sp'))
        odenen_input = TextInput(text=str(mevcut_odenen), multiline=False, input_type='number', hint_text=f"0-{orijinal_tutar}", font_size='50sp')
        content.add_widget(odenen_input)
    
        content.add_widget(Label(text="Ödenecek Tutar:", size_hint_y=None, height=60, font_size='14sp'))
        odenecek_display = Label(text=str(mevcut_odenecek), size_hint_y=None, height=40, color=self.danger_color, font_size='16sp', bold=True)
        content.add_widget(odenecek_display)
    
        button_layout = BoxLayout(size_hint_y=None, height=90, spacing=10)
        btn_duzelt = RoundedButton(text='DÜZELT', size_hint_x=0.33, background_color=self.success_color)
        btn_sil = RoundedButton(text='SİL', size_hint_x=0.33, background_color=self.danger_color)
        btn_vazgec = RoundedButton(text='VAZGEÇ', size_hint_x=0.33, background_color=get_color_from_hex('#95A5A6'))
        button_layout.add_widget(btn_duzelt)
        button_layout.add_widget(btn_sil)
        button_layout.add_widget(btn_vazgec)
        content.add_widget(button_layout)
    
        popup = Popup(title='Düzenle/Sil', content=content, size_hint=(0.9, 0.6), auto_dismiss=False)
    
        def update_odenecek(*args):
            try:
                yeni_odenen = int(odenen_input.text or 0)
                yeni_odenecek = orijinal_tutar - yeni_odenen
                if yeni_odenecek < 0:
                    yeni_odenecek = 0
                    yeni_odenen = orijinal_tutar
                    odenen_input.text = str(yeni_odenen)
                odenecek_display.text = str(yeni_odenecek)
            except ValueError:
                odenecek_display.text = "Hata"
        odenen_input.bind(text=update_odenecek)
        update_odenecek()
    
        def duzelt(instance):
            try:
                yeni_tarih = f"{gun_spinner.text}.{ay_spinner.text}.{yil_spinner.text}"
                yeni_aciklama = aciklama_input.text.strip()
                yeni_odenen = int(odenen_input.text or 0)
                
                # Yeni kalanı hesapla
                yeni_kalan = orijinal_tutar - yeni_odenen
                if yeni_kalan < 0:
                    yeni_kalan = 0
                
                yeni_odemeler = []
                for odeme in self.secilen_kisi.get('odeme_durumu', []):
                    if odeme.get('id') == odeme_id:
                        yeni_odemeler.append({
                            "id": odeme_id,
                            "tarih": yeni_tarih,
                            "aciklama": yeni_aciklama,
                            "odenen": yeni_odenen,
                            "tarih_kaydi": datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                        })
                    else:
                        yeni_odemeler.append(odeme)
    
                self.secilen_kisi['odeme_durumu'] = yeni_odemeler
                tarih_label_widget.text = yeni_tarih
                odenen_label_widget.text = str(yeni_odenen)
                kalan_label_widget.text = str(yeni_kalan)  # Kalan etiketini güncelle
                
                self.kaydet_odeme(None)
                popup.dismiss()
                
                # Ekranı yenile
                self.main_layout.clear_widgets()
                self.create_odeme_girisi_screen()
                
                popup_bilgi = Popup(title='Başarılı', content=Label(text=f'Düzenleme kaydedildi: {yeni_aciklama} - {yeni_tarih}'), size_hint=(0.6, 0.3))
                popup_bilgi.open()
            except Exception as e:
                popup_hata = Popup(title='Hata', content=Label(text=str(e)), size_hint=(0.6, 0.3))
                popup_hata.open()
    
        def sil(instance):
            yeni_odemeler = [odeme for odeme in self.secilen_kisi.get('odeme_durumu', []) if odeme.get('id') != odeme_id]
            self.secilen_kisi['odeme_durumu'] = yeni_odemeler
            self.kaydet_odeme(None)
            popup.dismiss()
            self.main_layout.clear_widgets()
            self.create_odeme_girisi_screen()
            Popup(title='Başarılı', content=Label(text='Kayıt silindi.'), size_hint=(0.6, 0.3)).open()
    
        def vazgec(instance):
            popup.dismiss()
    
        btn_duzelt.bind(on_press=duzelt)
        btn_sil.bind(on_press=sil)
        btn_vazgec.bind(on_press=vazgec)
        popup.open()
#**    
    def kaydet_odeme(self, instance):
        if not hasattr(self, 'secilen_kisi'):
            return
        
        if not hasattr(self, 'kisi_listesi') or not self.kisi_listesi:
            if os.path.exists(self.data_file):
                try:
                    with open(self.data_file, 'r', encoding='utf-8') as f:
                        self.kisi_listesi = json.load(f)
                except:
                    self.kisi_listesi = []
            else:
                self.kisi_listesi = []
    
        found_in_list = False
        for i, kisi in enumerate(self.kisi_listesi):
            if kisi.get('ad_soyad') == self.secilen_kisi.get('ad_soyad') and \
               kisi.get('sinif') == self.secilen_kisi.get('sinif') and \
               kisi.get('grup') == self.secilen_kisi.get('grup'):
                self.kisi_listesi[i] = self.secilen_kisi
                found_in_list = True
                break
        if not found_in_list:
            self.kisi_listesi.append(self.secilen_kisi)
    
        try:
            with open(self.data_file, 'w', encoding='utf-8') as f:
                json.dump(self.kisi_listesi, f, ensure_ascii=False, indent=4)
            print(f"BAŞARILI: {self.secilen_kisi.get('ad_soyad')} verisi kaydedildi.")
        except Exception as e:
            print(f"Dosya kaydetme hatası: {e}")
    
    def go_back_to_ara_sonuclari(self, instance):
        self.open_ara(None)

    def open_yedek(self, instance):
        self.main_layout.clear_widgets()
        self.create_yedek_screen()
    
    def create_yedek_screen(self):
        layout = FloatLayout()
        title_label = Label(
            text='YEDEK',
            size_hint=(0.8, 0.08),
            pos_hint={'x': 0.1, 'top': 0.98},
            color=self.text_dark,
            bold=True,
            font_size='20sp',
            halign='center'
        )
        layout.add_widget(title_label)
        ayarlar = self.ayarlari_yukle()
        mevcut_aralik = str(ayarlar.get("otomatik_yedekleme_araligi_gun", 1))
        aralik_label = Label(
            text='Otomatik Yedekleme (gün):',
            size_hint=(0.5, 0.05),
            pos_hint={'x': 0.05, 'y': 0.85},
            color=self.text_dark,
            font_size='14sp',
            halign='left'
        )
        layout.add_widget(aralik_label)
        self.aralik_spinner = RoundedSpinner(
            text=mevcut_aralik,
            values=[str(i) for i in range(0, 31)],
            size_hint=(0.2, 0.06),
            pos_hint={'x': 0.65, 'y': 0.85},
            font_size='14sp'
        )
        layout.add_widget(self.aralik_spinner)
        son_yedek_label_metni = "Son Oto.Yedek Tarihi: "
        son_yedek_tarihi_str = ayarlar.get("son_yedekleme_tarihi")
        if son_yedek_tarihi_str:
            try:
                son_yedek_label_metni += datetime.datetime.fromisoformat(son_yedek_tarihi_str).strftime('%d.%m.%Y %H:%M')
            except:
                son_yedek_label_metni += "Okunamadı"
        else:
            son_yedek_label_metni += "Yok"
        son_yedek_info_label = Label(
            text=son_yedek_label_metni,
            size_hint=(0.9, 0.05),
            pos_hint={'x': 0.05, 'y': 0.80},
            color=self.text_dark,
            font_size='12sp',
            halign='left'
        )
        layout.add_widget(son_yedek_info_label)

        btn_yedekle = RoundedButton(
            text='M.YEDEKLE',
            size_hint=(0.35, 0.15),
            pos_hint={'x': 0.1, 'y': 0.60},
            background_color=self.success_color,
            color=self.text_light,
            font_size='16sp',
            bold=True
        )
        btn_yedekle.bind(on_press=self.yedekle)
        layout.add_widget(btn_yedekle)
        
        btn_konum = RoundedButton(
            text='YEDEK\nKONUMU',
            size_hint=(0.35, 0.15),
            pos_hint={'x': 0.60, 'y': 0.40},
            background_color=self.primary_color,
            color=self.text_light,
            font_size='14sp',
            bold=True,
            halign='center'
        )
        btn_konum.bind(on_press=self.set_backup_path)
        layout.add_widget(btn_konum)
        
        btn_otomatik_ayar_kaydet = RoundedButton(
            text='OTOMATİK\nKAYDET',
            size_hint=(0.35, 0.15),
            pos_hint={'x': 0.1, 'y': 0.20},
            background_color=self.warning_color,
            color=self.text_light,
            font_size='14sp',
            bold=True,
            halign='center'
        )
        btn_otomatik_ayar_kaydet.bind(on_press=self.otomatik_ayar_kaydet)
        layout.add_widget(btn_otomatik_ayar_kaydet)
        
        btn_geri_don = RoundedButton(
            text='YEDEKTEN\nGERİ DÖN',
            size_hint=(0.35, 0.15),
            pos_hint={'x': 0.60, 'y': 0.60},
            background_color=self.danger_color,
            color=self.text_light,
            font_size='16sp',
            bold=True
        )
        btn_geri_don.bind(on_press=self.restore_from_backup)
        layout.add_widget(btn_geri_don)
        
        btn_excel = RoundedButton(
            text='EXCEL\nTÜM LİSTE',
            size_hint=(0.35, 0.15),
            pos_hint={'x': 0.1, 'y': 0.40},
            background_color=self.accent_color,
            color=self.text_light,
            font_size='14sp',
            bold=True,
            halign='center'
        )
        btn_excel.bind(on_press=self.export_to_excel)
        layout.add_widget(btn_excel)
        
        btn_sifirla = RoundedButton(
            text='SIFIRLA',
            size_hint=(0.35, 0.15),
            pos_hint={'x': 0.60, 'y': 0.20},
            background_color=self.danger_color,
            color=self.text_light,
            font_size='16sp',
            bold=True
        )
        btn_sifirla.bind(on_press=self.show_reset_popup)
        layout.add_widget(btn_sifirla)
        
        btn_geri = RoundedButton(
            text='GERİ',
            size_hint=(0.35, 0.08),
            pos_hint={'x': 0.60, 'y': 0.01},
            background_color=self.danger_color,
            color=self.text_light,
            font_size='16sp',
            bold=True
        )
        btn_geri.bind(on_press=self.go_back)
        layout.add_widget(btn_geri)
        
        self.main_layout.add_widget(layout)

    def show_reset_popup(self, instance):
        content = BoxLayout(orientation='vertical', padding=12, spacing=62)
        title = Label(text="TÜMÜNÜ SİL!!!?", size_hint_y=None, height=60)
        content.add_widget(title)
        btn_yes = RoundedButton(text='Evet', size_hint_y=None, height=80, background_color=self.danger_color)
        btn_no = RoundedButton(text='Hayır', size_hint_y=None, height=250)
        content.add_widget(btn_yes)
        content.add_widget(btn_no)
        popup = Popup(title='Sıfırlama Onayı', content=content, size_hint=(0.6, 0.4), auto_dismiss=False)
        def on_yes(instance):
            self.reset_all_data()
            popup.dismiss()
        def on_no(instance):
            popup.dismiss()
        btn_yes.bind(on_press=on_yes)
        btn_no.bind(on_press=on_no)
        popup.open()
    
    def reset_all_data(self):
        if os.path.exists(self.data_file):
            try:
                with open(self.data_file, 'r', encoding='utf-8') as f:
                    data_list = json.load(f)
                    if not isinstance(data_list, list):
                        data_list = []
            except Exception as e:
                print(f"Veri okuma hatası: {e}")
                return
            filtered_list = [
                k for k in data_list 
                if k.get('ad_soyad') == 'ÜCRET_VERISI'
            ]
            with open(self.data_file, 'w', encoding='utf-8') as f:
                json.dump(filtered_list, f, ensure_ascii=False, indent=4)
            print("Tüm veriler sıfırlandı, sadece ÜCRET_VERISI korundu.")
            popup = Popup(title='Başarılı', content=Label(text='Tüm veriler sıfırlandı.'), size_hint=(0.6, 0.3))
            popup.open()
        else:
            popup = Popup(title='Bilgi', content=Label(text='Veri dosyası bulunamadı.'), size_hint=(0.6, 0.3))
            popup.open()
    
    def yedekle(self, instance):
        self.otomatik_yedekle()
        popup = Popup(title='Başarılı', content=Label(text='Manüel yedekleme tamamlandı.'), size_hint=(0.6, 0.3))
        popup.open()
    
    def set_backup_path(self, instance):
        popup = KlasorSecimPopup(self.set_backup_path_callback)
        popup.open()
    
    def set_backup_path_callback(self, path):
        eski_path = self.backup_path
        os.makedirs(path, exist_ok=True)
        ayarlar = self.ayarlari_yukle()
        ayarlar["backup_path"] = path
        self.ayarlari_kaydet(ayarlar)
        dosyalar = ['ZDhesapYDK.json', 'ayarlar.json']
        for dosya in dosyalar:
            eski_dosya = os.path.join(eski_path, dosya)
            yeni_dosya = os.path.join(path, dosya)
            if os.path.exists(eski_dosya):
                shutil.move(eski_dosya, yeni_dosya)
        self.backup_path = path
        self.data_file = os.path.join(path, 'ZDhesapYDK.json')
        popup = Popup(title='Başarılı', content=Label(text=f"Yedekleme dizini güncellendi:\n{path}\n\nTüm dosyalar taşındı."), size_hint=(0.8, 0.4))
        popup.open()
    
    def otomatik_ayar_kaydet(self, instance):
        try:
            aralik = int(self.aralik_spinner.text)
            ayarlar = self.ayarlari_yukle()
            ayarlar["otomatik_yedekleme_araligi_gun"] = aralik
            self.ayarlari_kaydet(ayarlar)
            popup = Popup(title='Başarılı', content=Label(text=f'Otomatik yedekleme aralığı {aralik} gün olarak kaydedildi.'), size_hint=(0.8, 0.4))
            popup.open()
        except ValueError:
            popup = Popup(title='Hata', content=Label(text='Geçersiz bir değer girdiniz.'), size_hint=(0.6, 0.3))
            popup.open()
    
    def restore_from_backup(self, instance):
        popup = KlasorSecimPopup(self.restore_from_backup_callback)
        popup.open()
    
    def restore_from_backup_callback(self, path):
        try:
            backup_files = glob.glob(os.path.join(path, "backup_*.json"))
            if not backup_files:
                popup = Popup(title='Hata', content=Label(text='Bu klasörde yedek dosyası bulunamadı.'), size_hint=(0.6, 0.3))
                popup.open()
                return
            backup_files.sort(key=os.path.getmtime, reverse=True)
            latest_backup = backup_files[0]
            shutil.copy(latest_backup, self.data_file)
            popup = Popup(title='Başarılı', content=Label(text=f"Yedekten geri yükleme tamamlandı: {os.path.basename(latest_backup)}"), size_hint=(0.8, 0.4))
            popup.open()
        except Exception as e:
            popup = Popup(title='Hata', content=Label(text=f"Geri yükleme sırasında hata oluştu: {e}"), size_hint=(0.8, 0.4))
            popup.open()
    
    def export_to_excel(self, instance):
        try:
            if os.path.exists(self.data_file):
                with open(self.data_file, 'r', encoding='utf-8') as f:
                    data_list = json.load(f)
                    if not isinstance(data_list, list):
                        data_list = []
            else:
                data_list = []
    
            ogrenci_verileri = [k for k in data_list if k.get('ad_soyad') != 'ÜCRET_VERISI']
            df = pd.DataFrame(ogrenci_verileri)
            excel_path = os.path.join(self.backup_path, "ZD_Ogrenci_Listesi.xlsx")
            df.to_excel(excel_path, index=False)
            popup = Popup(title='Başarılı', content=Label(text=f"Excel dosyası oluşturuldu:\n{excel_path}"), size_hint=(0.8, 0.4))
            popup.open()
        except Exception as e:
            popup = Popup(title='Hata', content=Label(text=f"Excel aktarımı sırasında hata:\n{e}"), size_hint=(0.8, 0.4))
            popup.open()

    def open_ogrenciler_listesi(self, instance):
        """'Öğrenciler' butonuna basıldığında yeni ekranı oluşturur ve açar."""
        self.main_layout.clear_widgets()
        self.create_ogrenciler_listesi_screen()
    
    def create_ogrenciler_listesi_screen(self):
        """Tüm öğrencileri ve aylık taksitlerini listeleyen ekranı oluşturur."""
        layout = FloatLayout()
    
        kisi_listesi = []
        if os.path.exists(self.data_file):
            try:
                with open(self.data_file, 'r', encoding='utf-8') as f:
                    kisi_listesi = json.load(f)
                if not isinstance(kisi_listesi, list):
                    kisi_listesi = []
            except Exception:
                kisi_listesi = []
    
        ogrenciler = []
        for k in kisi_listesi:
            if k.get('ad_soyad') == 'ÜCRET_VERISI':
                continue
            _, _, kalan = self._hesapla_kisi_bakiyesi(k)
            if kalan > 0:
                ogrenciler.append(k)
    
        def sinif_grup_anahtari(k):
            sinif = k.get('sinif', '99')
            grup = k.get('grup', '99')
            try:
                sinif_sayi = int(sinif)
            except ValueError:
                sinif_sayi = 99
            return (sinif_sayi, sinif, grup)
    
        ogrenciler.sort(key=sinif_grup_anahtari)
    
        toplam_ogrenci = len(ogrenciler)
        title_label = Label(
            text=f'ÖĞRENCİLER ( {toplam_ogrenci} kişi)',
            size_hint=(0.9, 0.08),
            pos_hint={'x': 0.05, 'top': 0.98},
            color=self.text_dark,
            bold=True,
            font_size='20sp',
            halign='center'
        )
        layout.add_widget(title_label)
    
        headers = ['#', 'Ad Soyad', 'S/G', 'Taksit']
        col_widths = [0.10, 0.45, 0.20, 0.25]
        start_x = 0.01
        current_x = start_x
        for i, header in enumerate(headers):
            label = Label(
                text=header,
                size_hint=(col_widths[i], 0.05),
                pos_hint={'x': current_x, 'y': 0.88},
                color=self.text_dark,
                font_size='16sp',
                bold=True,
                halign='center'
            )
            layout.add_widget(label)
            current_x += col_widths[i]
    
        scroll_view = ScrollView(size_hint=(0.98, 0.75), pos_hint={'x': 0.01, 'y': 0.12})
        content_layout = BoxLayout(orientation='vertical', size_hint_y=None, spacing=10, padding=[10, 10])
        content_layout.bind(minimum_height=content_layout.setter('height'))
        scroll_view.add_widget(content_layout)
        layout.add_widget(scroll_view)

        toplam_aylik_tutar = 0
        for i, ogrenci in enumerate(ogrenciler):
            row = BoxLayout(orientation='horizontal', size_hint_y=None, height=60)
        
            aylik_tutar = ogrenci.get('taksitleme_tutari', 0)
            if not aylik_tutar or aylik_tutar == 0:
                aylik_tutar = ogrenci.get('hesaplanan_tutar', 0)
            toplam_aylik_tutar += aylik_tutar
        
            row.add_widget(Label(text=str(i + 1), size_hint_x=0.10, color=self.text_dark, font_size='14sp'))
            row.add_widget(Label(text=ogrenci.get('ad_soyad', ''), size_hint_x=0.45, color=self.text_dark, font_size='14sp', halign='left'))
            row.add_widget(Label(text=f"{ogrenci.get('sinif', '')}/{ogrenci.get('grup', '')}", size_hint_x=0.20, color=self.text_dark, font_size='14sp'))
            row.add_widget(Label(text=f"{int(aylik_tutar)} ₺", size_hint_x=0.25, color=self.success_color, font_size='14sp', bold=True))
        
            ayirac_ekle(row)
            content_layout.add_widget(row)
        
        aylik_ortalama = toplam_aylik_tutar / toplam_ogrenci if toplam_ogrenci > 0 else 0
        toplam_tutar_label = Label(
            text=f'Aylık Tak.Top: {int(toplam_aylik_tutar)} ₺ | Ay-Ort: {int(aylik_ortalama)} ₺',
            size_hint=(0.9, 0.05),
            pos_hint={'x': 0.05, 'y': 0.07},
            color=(0.8, 0.4, 0.2, 1),
            font_size='16sp',
            bold=True,
            halign='center'
        )
        layout.add_widget(toplam_tutar_label)
        
        btn_geri = RoundedButton(
            text='GERİ',
            size_hint=(0.44, 0.07),
            pos_hint={'x': 0.51, 'y': 0.01},
            background_color=self.danger_color,
            color=self.text_light,
            font_size='16sp',
            bold=True
        )
        btn_geri.bind(on_press=self.go_back)
        layout.add_widget(btn_geri)
        
        btn_ss_al = RoundedButton(
            text='SS AL',
            size_hint=(0.44, 0.07),
            pos_hint={'x': 0.05, 'y': 0.01},
            background_color=self.success_color,
            color=self.text_light,
            font_size='15sp',
            bold=True
        )
        def capture_ogrenciler(instance):
            self.capture_scroll_content(content_layout, 'ÖĞRENCİ LİSTESİ', t_odenen=toplam_aylik_tutar, t_odenecek=0, t_kalan=0)
        btn_ss_al.bind(on_press=capture_ogrenciler)
        layout.add_widget(btn_ss_al)
        
        self.main_layout.add_widget(layout)
 
    def open_ayrilan_listesi(self, instance):
        """'Ayrılan' butonuna basıldığında ayrılan öğrenciler ekranını açar."""
        self.main_layout.clear_widgets()
        self.create_ayrilan_listesi_screen()
#**  
    def create_ayrilan_listesi_screen(self):
        """Toplam kalan borcu = 0 olan (ayrılan) öğrencileri listeleyen ekranı oluşturur."""
        layout = FloatLayout()
    
        kisi_listesi = []
        if os.path.exists(self.data_file):
            try:
                with open(self.data_file, 'r', encoding='utf-8') as f:
                    kisi_listesi = json.load(f)
                if not isinstance(kisi_listesi, list):
                    kisi_listesi = []
            except Exception:
                kisi_listesi = []
    
        ayrilan_ogrenciler = []
        for k in kisi_listesi:
            if k.get('ad_soyad') == 'ÜCRET_VERISI':
                continue
            toplam_odenecek, toplam_odenen, kalan = self._hesapla_kisi_bakiyesi(k)
            if int(kalan) == 0 and toplam_odenecek > 0:
                ayrilan_ogrenciler.append((k, toplam_odenen))
    
        def sinif_grup_anahtari(item):
            k = item[0]
            sinif = k.get('sinif', '99')
            grup = k.get('grup', '99')
            try:
                sinif_sayi = int(sinif)
            except ValueError:
                sinif_sayi = 99
            try:
                grup_sayi = int(grup)
            except ValueError:
                grup_sayi = 99
            return (sinif_sayi, sinif, grup_sayi, grup)
    
        ayrilan_ogrenciler.sort(key=sinif_grup_anahtari)
    
        toplam_kisi = len(ayrilan_ogrenciler)
    
        title_label = Label(
            text=f'AYRILAN ÖĞRENCİLER ({toplam_kisi} kişi)',
            size_hint=(0.9, 0.08),
            pos_hint={'x': 0.05, 'top': 0.98},
            color=self.danger_color,
            bold=True,
            font_size='18sp',
            halign='center'
        )
        layout.add_widget(title_label)
    
        headers = ['#', 'Ad Soyad', 'S/G', 'Top. Ödenen']
        col_widths = [0.08, 0.46, 0.16, 0.28]
        start_x = 0.01
        current_x = start_x
        for i, header in enumerate(headers):
            label = Label(
                text=header,
                size_hint=(col_widths[i], 0.05),
                pos_hint={'x': current_x, 'y': 0.88},
                color=self.text_dark,
                font_size='15sp',
                bold=True,
                halign='center'
            )
            layout.add_widget(label)
            current_x += col_widths[i]
    
        scroll_view = ScrollView(size_hint=(0.98, 0.73), pos_hint={'x': 0.01, 'y': 0.14})
        content_layout = BoxLayout(orientation='vertical', size_hint_y=None, spacing=8, padding=[5, 5])
        content_layout.bind(minimum_height=content_layout.setter('height'))
        scroll_view.add_widget(content_layout)
        layout.add_widget(scroll_view)
    
        toplam_odenen_genel = 0
        for i, (ogrenci, odenen_toplam) in enumerate(ayrilan_ogrenciler):
            row = BoxLayout(orientation='horizontal', size_hint_y=None, height=55)
            toplam_odenen_genel += odenen_toplam
    
            row.add_widget(Label(text=str(i + 1), size_hint_x=0.08, color=self.text_dark, font_size='14sp', halign='center'))
            row.add_widget(Label(text=ogrenci.get('ad_soyad', ''), size_hint_x=0.46, color=self.danger_color, font_size='14sp', halign='left', bold=True))
            row.add_widget(Label(text=f"{ogrenci.get('sinif', '')}/{ogrenci.get('grup', '')}", size_hint_x=0.18, color=self.text_dark, font_size='14sp', halign='center'))
            row.add_widget(Label(text=f"{int(odenen_toplam)} ₺", size_hint_x=0.28, color=self.success_color, font_size='14sp', bold=True, halign='center'))
    
            ayirac_ekle(row)
            content_layout.add_widget(row)
    
        toplam_label = Label(
            text=f'TOPLAM Ödenen Taksitler: {int(toplam_odenen_genel)} ₺',
            size_hint=(0.9, 0.05),
            pos_hint={'x': 0.05, 'y': 0.08},
            color=(0.8, 0.4, 0.2, 1),
            font_size='15sp',
            bold=True,
            halign='center'
        )
        layout.add_widget(toplam_label)
    
        btn_geri = RoundedButton(
            text='GERİ',
            size_hint=(0.9, 0.07),
            pos_hint={'x': 0.05, 'y': 0.01},
            background_color=self.danger_color,
            color=self.text_light,
            font_size='16sp',
            bold=True
        )
        btn_geri.bind(on_press=self.go_back)
        layout.add_widget(btn_geri)
    
        self.main_layout.add_widget(layout)
#***
    def open_mod_listesi(self, instance):
        """'Mod' butonuna basıldığında mod listesi ekranını açar."""
        self.main_layout.clear_widgets()
        self.create_mod_listesi_screen()

    def create_mod_listesi_screen(self):
        """Mod listesi ekranını oluşturur - tüm öğrencilerin mod bilgilerini listeler."""
        layout = FloatLayout()
    
        # Veri dosyasını oku
        kisi_listesi = []
        if os.path.exists(self.data_file):
            try:
                with open(self.data_file, 'r', encoding='utf-8') as f:
                    kisi_listesi = json.load(f)
                if not isinstance(kisi_listesi, list):
                    kisi_listesi = []
            except Exception:
                kisi_listesi = []
    
        # ÜCRET_VERISI hariç tüm öğrencileri al
        self.mod_kisi_listesi = [
            k for k in kisi_listesi 
            if k.get('ad_soyad') != 'ÜCRET_VERISI'
        ]
    
        # Sınıf sırasına göre sırala
        def sinif_sirala(k):
            sinif = k.get('sinif', '99')
            try:
                sinif_sayi = int(sinif)
            except ValueError:
                sinif_sayi = 99
            grup = k.get('grup', '99')
            try:
                grup_sayi = int(grup)
            except ValueError:
                grup_sayi = 99
            return (sinif_sayi, sinif, grup_sayi, grup)
        
        self.mod_kisi_listesi.sort(key=sinif_sirala)
        self.mod_ayrilan_gizle = False
    
        toplam_kisi = len(self.mod_kisi_listesi)
    
        # Başlık
        title_label = Label(
            text=f'MOD LİSTESİ (Toplam: {toplam_kisi} öğrenci)',
            size_hint=(0.9, 0.08),
            pos_hint={'x': 0.05, 'top': 0.98},
            color=self.text_dark,
            bold=True,
            font_size='20sp',
            halign='center'
        )
        layout.add_widget(title_label)
    
        # ARAMA KUTUSU
        self.mod_arama_input = TextInput(
            multiline=False,
            size_hint=(0.9, 0.05),
            pos_hint={'x': 0.05, 'y': 0.86},
            hint_text='S,P,E,T,s,p,e,t,standart,performans,elite,tüm koç',
            font_size='14sp',
            halign='left'
        )
        self.mod_arama_input.bind(text=self.filtrele_mod_listesi)
        layout.add_widget(self.mod_arama_input)
    
        # === TÜM İÇERİK TEK BİR ScrollView İÇİNDE ===
        scroll_view = ScrollView(size_hint=(0.98, 0.75), pos_hint={'x': 0.01, 'y': 0.12})
        
        # Ana container (başlıklar + listeyi içerecek)
        self.mod_main_container = BoxLayout(orientation='vertical', size_hint_y=None, spacing=5)
        self.mod_main_container.bind(minimum_height=self.mod_main_container.setter('height'))
        
        # === SÜTUN BAŞLIKLARI ===
        header_row = BoxLayout(size_hint_y=None, height=50, spacing=5)
        
        # Arka plan rengi
        with header_row.canvas.before:
            Color(0.85, 0.85, 0.85, 1)
            self.header_bg_rect = Rectangle(size=header_row.size, pos=header_row.pos)
        
        def update_header_bg(instance, value):
            if hasattr(self, 'header_bg_rect'):
                self.header_bg_rect.pos = instance.pos
                self.header_bg_rect.size = instance.size
        header_row.bind(pos=update_header_bg, size=update_header_bg)
        
        headers = ['#', 'Ad Soyad', 'Sınıf', 'Grup', 'Mod', 'Başlama']
        genislikler = [0.08, 0.40, 0.12, 0.10, 0.13, 0.17]  # TOPLAM = 1.0
        
        for i, (header, genislik) in enumerate(zip(headers, genislikler)):
            lbl = Label(
                text=header,
                size_hint_x=genislik,
                color=self.text_dark,
                font_size='13sp',
                bold=True,
                halign='center',
                valign='middle'
            )
            lbl.bind(size=lbl.setter('text_size'))
            header_row.add_widget(lbl)
        
        self.mod_main_container.add_widget(header_row)
        
        # === LİSTE İÇERİĞİ ===
        self.mod_content_layout = BoxLayout(orientation='vertical', size_hint_y=None, spacing=3)
        self.mod_content_layout.bind(minimum_height=self.mod_content_layout.setter('height'))
        
        self.mod_main_container.add_widget(self.mod_content_layout)
        
        scroll_view.add_widget(self.mod_main_container)
        layout.add_widget(scroll_view)
    
        # BUTONLAR
        btn_ss_al = RoundedButton(
            text='SS AL',
            size_hint=(0.29, 0.07),
            pos_hint={'x': 0.03, 'y': 0.01},
            background_color=self.success_color,
            color=self.text_light,
            font_size='15sp',
            bold=True
        )
        btn_ss_al.bind(on_press=self.capture_mod_listesi_ss)
        layout.add_widget(btn_ss_al)

        self.btn_ayrilan_gizle = RoundedButton(
            text='AYRILAN\nGİZLE',
            size_hint=(0.34, 0.07),
            pos_hint={'x': 0.33, 'y': 0.01},
            background_color=self.warning_color,
            color=self.text_light,
            font_size='14sp',
            bold=True,
            halign='center'
        )
        self.btn_ayrilan_gizle.bind(on_press=self.toggle_ayrilan_gizle)
        layout.add_widget(self.btn_ayrilan_gizle)

        btn_geri = RoundedButton(
            text='GERİ',
            size_hint=(0.29, 0.07),
            pos_hint={'x': 0.68, 'y': 0.01},
            background_color=self.danger_color,
            color=self.text_light,
            font_size='15sp',
            bold=True
        )
        btn_geri.bind(on_press=self.go_back)
        layout.add_widget(btn_geri)

        self.main_layout.add_widget(layout)
    
        # Başlangıçta tüm listeyi göster
        self.filtrele_mod_listesi(None, "")

    def toggle_ayrilan_gizle(self, instance):
        """Borcu biten (ayrılan) öğrencileri gizler / tekrar gösterir."""
        self.mod_ayrilan_gizle = not getattr(self, 'mod_ayrilan_gizle', False)
        self.btn_ayrilan_gizle.text = 'AYRILAN\nGÖSTER' if self.mod_ayrilan_gizle else 'AYRILAN\nGİZLE'
        self.filtrele_mod_listesi(None, self.mod_arama_input.text)

    def filtrele_mod_listesi(self, instance, value):
        """Mod listesinde arama yapar (S,P,E,T veya mod isimleri ile)."""
        self.mod_content_layout.clear_widgets()
        
        arama_terimi = tr_lower(value).strip()
        
        kaynak = self.mod_kisi_listesi
        if getattr(self, 'mod_ayrilan_gizle', False):
            def ayrilan_mi(k):
                try:
                    t_odenecek, t_odenen, kalan = self._hesapla_kisi_bakiyesi(k)
                    return int(kalan) == 0 and t_odenecek > 0
                except Exception:
                    return False
            kaynak = [k for k in kaynak if not ayrilan_mi(k)]
        
        if not arama_terimi:
            filtrelenmis = kaynak[:]
        else:
            mod_esle = {
                's': 'standart',
                'p': 'performans', 
                'e': 'elite',
                't': 'tüm koç'
            }
            aranan_mod = mod_esle.get(arama_terimi, arama_terimi)
            filtrelenmis = [
                k for k in kaynak
                if aranan_mod in tr_lower(k.get('mod', ''))
            ]
        
        # SÜTUN GENİŞLİKLERİ (header ile aynı)
        genislikler = [0.08, 0.44, 0.12, 0.10, 0.13, 0.13]
        
        for i, kisi in enumerate(filtrelenmis):
            row = BoxLayout(orientation='horizontal', size_hint_y=None, height=40, spacing=2)
            
            mod_text = kisi.get('mod', 'standart')
            mod_kisaltma = {
                'standart': 'S',
                'performans': 'P',
                'elite': 'E',
                'tüm koç': 'T'
            }.get(mod_text, mod_text[:1].upper())
            
            baslama_text = kisi.get('baslama', 'N')
            
            # Zebra deseni (arka plan)
            if i % 2 == 1:
                with row.canvas.before:
                    Color(0.96, 0.96, 0.96, 1)
                    rect = Rectangle(size=row.size, pos=row.pos)
                row.bind(pos=lambda inst, pos: setattr(inst.canvas.before.children[-1], 'pos', pos) if inst.canvas.before.children else None,
                        size=lambda inst, size: setattr(inst.canvas.before.children[-1], 'size', size) if inst.canvas.before.children else None)
            
            # # sütunu
            lbl_no = Label(text=str(i + 1), size_hint_x=genislikler[0], color=self.text_dark, font_size='12sp', halign='center', valign='middle')
            lbl_no.bind(size=lbl_no.setter('text_size'))
            row.add_widget(lbl_no)
            
            # Ad Soyad sütunu
            lbl_ad = Label(text=kisi.get('ad_soyad', ''), size_hint_x=genislikler[1], color=self.text_dark, font_size='12sp', halign='left', valign='middle')
            lbl_ad.bind(size=lbl_ad.setter('text_size'))
            row.add_widget(lbl_ad)
            
            # Sınıf sütunu
            lbl_sinif = Label(text=kisi.get('sinif', ''), size_hint_x=genislikler[2], color=self.text_dark, font_size='12sp', halign='center', valign='middle')
            lbl_sinif.bind(size=lbl_sinif.setter('text_size'))
            row.add_widget(lbl_sinif)
            
            # Grup sütunu
            lbl_grup = Label(text=kisi.get('grup', ''), size_hint_x=genislikler[3], color=self.text_dark, font_size='12sp', halign='center', valign='middle')
            lbl_grup.bind(size=lbl_grup.setter('text_size'))
            row.add_widget(lbl_grup)
            
            # Mod sütunu
            lbl_mod = Label(text=mod_kisaltma, size_hint_x=genislikler[4], color=self.accent_color if mod_text != 'standart' else self.text_dark, font_size='13sp', bold=(mod_text != 'standart'), halign='center', valign='middle')
            lbl_mod.bind(size=lbl_mod.setter('text_size'))
            row.add_widget(lbl_mod)
            
            # Başlama sütunu
            lbl_baslama = Label(text=baslama_text, size_hint_x=genislikler[5], color=self.warning_color if baslama_text != 'N' else self.text_dark, font_size='12sp', bold=(baslama_text != 'N'), halign='center', valign='middle')
            lbl_baslama.bind(size=lbl_baslama.setter('text_size'))
            row.add_widget(lbl_baslama)
            
            ayirac_ekle(row)
            self.mod_content_layout.add_widget(row)
        
        if not filtrelenmis and arama_terimi:
            empty_row = BoxLayout(orientation='horizontal', size_hint_y=None, height=60)
            empty_row.add_widget(Label(
                text=f'"{value}" için kayıt bulunamadı.',
                size_hint_x=1,
                color=self.danger_color,
                font_size='14sp',
                halign='center',
                valign='middle'
            ))
            self.mod_content_layout.add_widget(empty_row)
#*  
    def capture_mod_listesi_ss(self, instance):
        """Mod listesi ekran görüntüsü - Ödeme al'daki gibi export_to_png ile"""
        try:
            from kivy.graphics import Color, Rectangle
            
            # İçerik layout'unu bul
            if not hasattr(self, 'mod_main_container'):
                raise Exception("Mod listesi içeriği bulunamadı!")
            
            content_widget = self.mod_main_container
            
            # Layout boyutlarını güncelle
            content_widget.do_layout()
            
            # BEYAZ ARKA PLAN EKLE (zorunlu)
            with content_widget.canvas.before:
                Color(1, 1, 1, 1)
                bg_rect = Rectangle(size=content_widget.size, pos=content_widget.pos)
            
            def update_bg(instance, value):
                if content_widget.canvas.before.children:
                    content_widget.canvas.before.children[-1].pos = instance.pos
                    content_widget.canvas.before.children[-1].size = instance.size
            content_widget.bind(pos=update_bg, size=update_bg)
            
            # Kayıt klasörü
            mod_klasoru = os.path.join(self.backup_path, "modlar")
            if not os.path.exists(mod_klasoru):
                os.makedirs(mod_klasoru, exist_ok=True)
            
            # Dosya adı
            timestamp = datetime.datetime.now().strftime('%Y%m%d_%H%M')
            filename = f"mod_listesi_{timestamp}.png"
            save_path = os.path.join(mod_klasoru, filename)
            
            # PNG OLARAK KAYDET (ödeme al'da çalışan yöntem)
            content_widget.export_to_png(save_path)
            
            # Geçici arka planı temizle
            content_widget.unbind(pos=update_bg, size=update_bg)
            content_widget.canvas.before.clear()
            
            # Android medya taraması
            if platform == 'android':
                try:
                    from jnius import autoclass
                    PythonActivity = autoclass('org.kivy.android.PythonActivity')
                    Intent = autoclass('android.content.Intent')
                    Uri = autoclass('android.net.Uri')
                    File = autoclass('java.io.File')
                    file = File(save_path)
                    intent = Intent(Intent.ACTION_MEDIA_SCANNER_SCAN_FILE)
                    intent.setData(Uri.fromFile(file))
                    PythonActivity.mActivity.sendBroadcast(intent)
                except:
                    pass
            
            popup = Popup(
                title='BAŞARILI',
                content=Label(text=f"Dosya kaydedildi:\n{filename}\n\nKonum: {mod_klasoru}", halign='center'),
                size_hint=(0.9, 0.5)
            )
            popup.open()
            
        except Exception as e:
            import traceback
            print(traceback.format_exc())
            popup = Popup(title='HATA', content=Label(text=f"SS alınamadı:\n{str(e)}"), size_hint=(0.8, 0.4))
            popup.open()
#**
    def is_valid_date_format(self, date_str):
        if len(date_str) != 8:
            return False
        if date_str[2] != '.' or date_str[5] != '.':
            return False
        day = date_str[0:2]
        month = date_str[3:5]
        year = date_str[6:8]
        if not (day.isdigit() and month.isdigit() and year.isdigit()):
            return False
        day = int(day)
        month = int(month)
        year = int(year)
        if not (1 <= day <= 31 and 1 <= month <= 12 and 0 <= year <= 99):
            return False
        return True
    

    
    def duzelt_ana_satir_tutari(self, aciklama_turu):
        content = BoxLayout(orientation='vertical', padding=20, spacing=10)
        title = Label(text=f"{aciklama_turu} Tutarını Düzenle", size_hint_y=None, height=40, font_size='16sp', bold=True)
        content.add_widget(title)
    
        if aciklama_turu == "peşinat":
            mevcut_tutar = self.secilen_kisi.get('pesinat_tutar', 0)
        else:
            mevcut_tutar = int(float(self.secilen_kisi.get('taksitleme_tutari', 0)))
            if mevcut_tutar == 0:
                mevcut_tutar = int(float(self.secilen_kisi.get('hesaplanan_tutar', 0)))
    
        input_tutar = TextInput(
            text=str(mevcut_tutar),
            multiline=False,
            input_type='number',
            hint_text="Yeni tutar",
            font_size='16sp'
        )
        content.add_widget(input_tutar)
    
        button_layout = BoxLayout(size_hint_y=None, height=50, spacing=10)
        btn_kaydet = RoundedButton(text='Düzenle', size_hint_x=0.5)
        btn_vazgec = RoundedButton(text='Vazgeç', size_hint_x=0.5, background_color=self.danger_color)
        button_layout.add_widget(btn_kaydet)
        button_layout.add_widget(btn_vazgec)
        content.add_widget(button_layout)
    
        popup = Popup(title='Tutar Düzenle', content=content, size_hint=(0.7, 0.55), auto_dismiss=False)
    
        def kaydet_tutar(instance):
            try:
                yeni_tutar = int(input_tutar.text or 0)
                if yeni_tutar < 0:
                    raise ValueError("Tutar negatif olamaz!")
                if aciklama_turu == "peşinat":
                    self.secilen_kisi['pesinat_tutar'] = yeni_tutar
                else:
                    self.secilen_kisi['taksitleme_tutari'] = yeni_tutar
                self.kaydet_odeme(None)
                self.main_layout.clear_widgets()
                self.create_odeme_girisi_screen()
                popup.dismiss()
            except Exception as e:
                hata = Popup(title='Hata', content=Label(text=str(e)), size_hint=(0.6, 0.3))
                hata.open()
    
        def vazgec(instance):
            popup.dismiss()
    
        btn_kaydet.bind(on_press=kaydet_tutar)
        btn_vazgec.bind(on_press=vazgec)
        popup.open()


    def open_foto_galeri(self, instance):
        self.main_layout.clear_widgets()
        layout = FloatLayout()
        
        title_label = Label(
            text='FOTOĞRAF GALERİSİ',
            size_hint=(0.8, 0.08),
            pos_hint={'x': 0.1, 'top': 0.98},
            color=self.text_dark,
            bold=True,
            font_size='20sp',
            halign='center'
        )
        layout.add_widget(title_label)
        
        btn_odeme_fotolar = RoundedButton(
            text='ÖDEMELER',
            size_hint=(0.4, 0.15),
            pos_hint={'x': 0.05, 'y': 0.6},
            background_color=self.primary_color,
            color=self.text_light,
            font_size='18sp',
            bold=True
        )
        btn_odeme_fotolar.bind(on_release=lambda x: self.listele_fotolar("ödemeler"))
        layout.add_widget(btn_odeme_fotolar)
        
        btn_mod_fotolar = RoundedButton(
            text='MODLAR',
            size_hint=(0.4, 0.15),
            pos_hint={'x': 0.55, 'y': 0.6},
            background_color=self.accent_color,
            color=self.text_light,
            font_size='18sp',
            bold=True
        )
        btn_mod_fotolar.bind(on_release=lambda x: self.listele_fotolar("modlar"))
        layout.add_widget(btn_mod_fotolar)
        
        btn_geri = RoundedButton(
            text='GERİ',
            size_hint=(0.9, 0.08),
            pos_hint={'x': 0.05, 'y': 0.1},
            background_color=self.danger_color,
            color=self.text_light,
            font_size='18sp',
            bold=True
        )
        btn_geri.bind(on_release=lambda x: self.create_main_screen())
        layout.add_widget(btn_geri)
        
        self.main_layout.add_widget(layout)

    def listele_fotolar(self, klasor_adi, arama_metni=""):
        self.main_layout.clear_widgets()
        layout = FloatLayout()
        
        # Başlık
        title_label = Label(
            text=f'{klasor_adi.upper()} FOTOĞRAFLARI',
            size_hint=(0.8, 0.08),
            pos_hint={'x': 0.1, 'top': 0.98},
            color=self.text_dark,
            bold=True,
            font_size='20sp',
            halign='center'
        )
        layout.add_widget(title_label)
        
        # Arama Kutusu (TextInput)
        search_input = TextInput(
            text=arama_metni,
            hint_text='Kişi Ara...',
            size_hint=(0.9, 0.07),
            pos_hint={'x': 0.05, 'top': 0.90},
            multiline=False,
            font_size='16sp',
            background_color=[1, 1, 1, 1],
            foreground_color=[0, 0, 0, 1],
            padding=[10, 10]
        )
        # Her harf yazıldığında listeyi güncelle
        search_input.bind(text=lambda instance, value: self.filtrele_fotolar(klasor_adi, value))
        layout.add_widget(search_input)
        
        # ScrollView ve Grid
        scroll = ScrollView(size_hint=(0.9, 0.65), pos_hint={'x': 0.05, 'y': 0.15})
        grid = BoxLayout(orientation='vertical', size_hint_y=None, spacing=10, padding=10)
        grid.bind(minimum_height=grid.setter('height'))
        
        path = os.path.join(self.backup_path, klasor_adi)
        if os.path.exists(path):
            import glob
            # Dosyaları önce isme (A-Z), sonra tarihe göre sırala
            # Dosya isimleri formatı: Odeme_Kisi_Adi_YilAyGun_SaatDakika.png veya mod_listesi_YilAyGun_SaatDakika.png
            files = sorted(glob.glob(os.path.join(path, "*.png")), key=lambda x: (os.path.basename(x).lower(), os.path.getmtime(x)))
            
            # Filtreleme mantığı
            bulundu = False
            for f in files:
                fname = os.path.basename(f)
                # Arama metni boşsa veya dosya adında geçiyorsa göster
                if not arama_metni or tr_lower(arama_metni) in tr_lower(fname):
                    bulundu = True
                    btn = RoundedButton(
                        text=fname,
                        size_hint_y=None,
                        height=100,
                        background_color=self.secondary_color,
                        color=self.text_light
                    )
                    
                    # Tıklama durumunu takip etmek için değişkenler
                    btn.long_press_triggered = False
                    btn.long_press_event = None
                    
                    def on_btn_touch_down(instance, touch, p=f, k=klasor_adi, b=btn):
                        if instance.collide_point(*touch.pos):
                            b.long_press_triggered = False
                            # Uzun tıklama tetiklendiğinde bayrağı işaretle
                            def trigger_long_press(dt):
                                b.long_press_triggered = True
                                self.silme_onayi_popup(p, k)
                            
                            b.long_press_event = Clock.schedule_once(trigger_long_press, 1.0)
                            return True
                        return False

                    def on_btn_touch_up(instance, touch, p=f, k=klasor_adi, b=btn):
                        if instance.collide_point(*touch.pos):
                            if b.long_press_event:
                                Clock.unschedule(b.long_press_event)
                                b.long_press_event = None
                            
                            # Eğer uzun tıklama tetiklenmediyse normal tıklama (görüntüleme) yap
                            if not b.long_press_triggered:
                                self.goster_foto(p, k)
                            
                            return True
                        return False

                    btn.bind(on_touch_down=on_btn_touch_down, on_touch_up=on_btn_touch_up)
                    # on_press'i iptal ediyoruz çünkü touch_up içinde manuel kontrol ediyoruz
                    grid.add_widget(btn)
            
            if not bulundu:
                grid.add_widget(Label(text="Eşleşen kayıt bulunamadı", color=self.text_dark, size_hint_y=None, height=100))
        else:
            grid.add_widget(Label(text="Henüz fotoğraf yok", color=self.text_dark, size_hint_y=None, height=100))
            
        scroll.add_widget(grid)
        layout.add_widget(scroll)
        
        # Geri Butonu
        btn_geri = RoundedButton(
            text='GERİ',
            size_hint=(0.9, 0.07),
            pos_hint={'x': 0.05, 'y': 0.05},
            background_color=self.danger_color,
            color=self.text_light,
            font_size='18sp',
            bold=True
        )
        btn_geri.bind(on_release=lambda x: self.open_foto_galeri(None))
        layout.add_widget(btn_geri)
        
        self.main_layout.add_widget(layout)

    def filtrele_fotolar(self, klasor_adi, value):
        self.listele_fotolar(klasor_adi, value)

    def silme_onayi_popup(self, path, klasor_adi):
        content = BoxLayout(orientation='vertical', padding=10, spacing=10)
        fname = os.path.basename(path)
        content.add_widget(Label(text=f"Bu fotoğrafı silmek istediğinize\nemin misiniz?\n\n{fname}", halign='center'))
        
        btn_layout = BoxLayout(size_hint_y=None, height=110, spacing=10)
        btn_evet = RoundedButton(text='SİL', background_color=self.danger_color)
        btn_hayir = RoundedButton(text='İPTAL', background_color=self.secondary_color)
        
        btn_layout.add_widget(btn_evet)
        btn_layout.add_widget(btn_hayir)
        content.add_widget(btn_layout)
        
        popup = Popup(title='Fotoğraf Sil', content=content, size_hint=(0.8, 0.4))
        
        def sil(instance):
            try:
                if os.path.exists(path):
                    os.remove(path)
                popup.dismiss()
                self.listele_fotolar(klasor_adi)
            except Exception as e:
                hata = Popup(title='Hata', content=Label(text=str(e)), size_hint=(0.7, 0.3))
                hata.open()
                
        btn_evet.bind(on_press=sil)
        btn_hayir.bind(on_press=popup.dismiss)
        popup.open()

    def goster_foto(self, path, klasor_adi):
        from kivy.uix.image import Image
        self.main_layout.clear_widgets()
        layout = FloatLayout()
        
        img = Image(source=path, size_hint=(0.9, 0.7), pos_hint={'x': 0.05, 'y': 0.25}, allow_stretch=True)
        layout.add_widget(img)
        
        btn_whatsapp = RoundedButton(
            text='WHATSAPP GÖNDER',
            size_hint=(0.4, 0.1),
            pos_hint={'x': 0.05, 'y': 0.15},
            background_color=self.success_color,
            color=self.text_light,
            font_size='14sp',
            bold=True
        )
        btn_whatsapp.bind(on_release=lambda x: self.whatsapp_paylas_v3(path))
        layout.add_widget(btn_whatsapp)
        
        btn_geri = RoundedButton(
            text='GERİ',
            size_hint=(0.4, 0.1),
            pos_hint={'x': 0.55, 'y': 0.15},
            background_color=self.danger_color,
            color=self.text_light,
            font_size='14sp',
            bold=True
        )
        btn_geri.bind(on_release=lambda x: self.listele_fotolar(klasor_adi))
        layout.add_widget(btn_geri)
        
        self.main_layout.add_widget(layout)

    def whatsapp_paylas_v3(self, image_path):
        if platform == 'android':
            try:
                from jnius import autoclass, cast
                PythonActivity = autoclass('org.kivy.android.PythonActivity')
                Intent = autoclass('android.content.Intent')
                Uri = autoclass('android.net.Uri')
                File = autoclass('java.io.File')
                Parcelable = autoclass('android.os.Parcelable')
                StrictMode = autoclass('android.os.StrictMode')
                VmPolicyBuilder = autoclass('android.os.StrictMode$VmPolicy$Builder')
                
                policy = VmPolicyBuilder().build()
                StrictMode.setVmPolicy(policy)
                
                file_obj = File(image_path)
                if not file_obj.exists():
                    p = Popup(title='Hata', content=Label(text="Dosya bulunamadı!"), size_hint=(0.8, 0.4))
                    p.open()
                    return

                uri = Uri.fromFile(file_obj)
                intent = Intent(Intent.ACTION_SEND)
                intent.setType("image/png")
                intent.putExtra(Intent.EXTRA_STREAM, cast(Parcelable, uri))
                intent.addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION)
                intent.setPackage("com.whatsapp")
                
                try:
                    PythonActivity.mActivity.startActivity(intent)
                except Exception:
                    intent.setPackage(None)
                    String = autoclass('java.lang.String')
                    CharSequence = autoclass('java.lang.CharSequence')
                    title = cast(CharSequence, String("Fotoğrafı Paylaş"))
                    chooser = Intent.createChooser(intent, title)
                    PythonActivity.mActivity.startActivity(chooser)
            except Exception as e:
                import traceback
                print(f"DEBUG PAYLASIM HATASI: {traceback.format_exc()}")
                p = Popup(title='Hata', content=Label(text=f"Paylaşım başlatılamadı."), size_hint=(0.9, 0.4))
                p.open()
        else:
            p = Popup(title='Bilgi', content=Label(text="Sadece Android"), size_hint=(0.8, 0.4))
            p.open()

if __name__ == '__main__':
    app = MainApp()
    app.run()