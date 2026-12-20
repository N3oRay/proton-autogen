%define __python /usr/bin/python3

Name:           proton-autogen
Version:        3.5.0
Release:        1%{?dist}
Summary:        Automatic Proton/Wine launcher for Windows executables

License:        MIT
URL:            https://github.com/N3oRay/proton-autogen
Source0:        %{name}-%{version}.tar.gz

BuildRequires:  python3-devel
BuildRequires:  python3-setuptools
BuildRequires:  python3-build
BuildRequires:  python3-installer
BuildRequires:  python3-wheel
BuildRequires:  python3-gobject
BuildRequires:  gobject-introspection-devel
BuildRequires:  gtk4-devel

Requires:       python3
Requires:       python3-pyyaml
Requires:       python3-gobject
Requires:       python3-rich
Requires:       python3-requests
Requires:       python3-psutil
Requires:       python3-xlib
Requires:       gtk4
Requires:       gdk-pixbuf2
Requires:       graphene

Recommends:     steam
Recommends:     wine
Recommends:     mangohud
Recommends:     gamemode
Recommends:     gamescope
Recommends:     nautilus
Recommends:     nemo
Recommends:     dolphin

BuildArch:      noarch

%description
Proton-Autogen automatically creates and configures Proton environments
for Windows games and applications, applying optimized settings for
the best compatibility.

Simply right-click a .exe file, select "Open with Proton-Autogen",
and launch the application without manual Steam configuration.

%prep
%setup -q -n %{name}-%{version}

%build
python3 -m build --wheel --no-isolation

%install
# Install Python package and resources
python3 -m installer --destdir="%{buildroot}" dist/*.whl

# Install launcher binary
install -Dm755 usr/bin/%{name} "%{buildroot}%{_bindir}/%{name}"

# Install shared resources
install -dm755 "%{buildroot}%{_datadir}/%{name}"
cp -a usr/share/%{name}/. "%{buildroot}%{_datadir}/%{name}/"

# Install desktop file
install -Dm644 usr/share/applications/%{name}.desktop \
    "%{buildroot}%{_datadir}/applications/%{name}.desktop"

# Install icon
install -Dm644 usr/share/icons/hicolor/256x256/apps/%{name}.png \
    "%{buildroot}%{_datadir}/icons/hicolor/256x256/apps/%{name}.png"

install -Dm644 usr/share/icons/hicolor/256x256/apps/%{name}.png \
    "%{buildroot}%{_datadir}/icons/hicolor/256x256/apps/io.github.N3oRay.ProtonAutogen.png"

# Install man page (if exists)
if [ -f debian/%{name}.1.gz ]; then
    install -Dm644 debian/%{name}.1.gz \
        "%{buildroot}%{_mandir}/man1/%{name}.1.gz"
fi

# Install Nautilus and Nemo integration
install -Dm644 usr/share/nautilus-python/extensions/proton_autogen_nautilus.py \
    "%{buildroot}%{_datadir}/nautilus-python/extensions/proton_autogen_nautilus.py" || true

install -Dm644 usr/share/nemo/actions/%{name}.nemo_action \
    "%{buildroot}%{_datadir}/nemo/actions/%{name}.nemo_action" || true

install -Dm644 usr/share/nemo/actions/%{name}-addux.nemo_action \
    "%{buildroot}%{_datadir}/nemo/actions/%{name}-addux.nemo_action" || true

# Install Dolphin/KDE integration
install -Dm644 usr/share/kio/servicemenus/%{name}.desktop \
    "%{buildroot}%{_datadir}/kio/servicemenus/%{name}.desktop" || true

# Install license
install -Dm644 LICENSE \
    "%{buildroot}%{_licensedir}/%{name}/LICENSE"

%check
# Test using Python import to verify the module can be imported
PYTHONPATH="%{buildroot}%{python3_sitelib}:$PYTHONPATH" python3 -c "from proton_autogen.config import VERSION; print(f'Module version: {VERSION}')"

# Test the installed binary with PYTHONPATH set
PYTHONPATH="%{buildroot}%{python3_sitelib}:$PYTHONPATH" %{buildroot}%{_bindir}/%{name} --version
PYTHONPATH="%{buildroot}%{python3_sitelib}:$PYTHONPATH" %{buildroot}%{_bindir}/%{name} --help

%files
%license LICENSE
%doc README.md
%{_bindir}/%{name}
%{python3_sitelib}/proton_autogen/
%{python3_sitelib}/proton_autogen-*.dist-info/
%{_datadir}/%{name}/
%{_datadir}/applications/%{name}.desktop
%{_datadir}/icons/hicolor/256x256/apps/%{name}.png
%{_datadir}/icons/hicolor/256x256/apps/io.github.N3oRay.ProtonAutogen.png
%{_datadir}/nemo/actions/%{name}.nemo_action
%{_datadir}/nemo/actions/%{name}-addux.nemo_action
%{_datadir}/kio/servicemenus/%{name}.desktop
%{_datadir}/nautilus-python/extensions/proton_autogen_nautilus.py
%{_mandir}/man1/%{name}.1.gz

%changelog
* Sun Dec 20 2026 N3oRay <n3oray77@gmail.com> - 3.5.0-1
- Added an htop-like performance monitoring dialog accessible from the CPU icon.
- Added a welcome notification displaying recent game play sessions.
- Added a seasonal Christmas and New Year theme.
- Added a YouTube link to the About dialog.
- Added comprehensive Steam integration with automatic game detection.
- Added automatic Steam compatibility prefix identification.
- Improved Steam game library management and integration.
- Added dedicated Steam application icons and improved game identification.
- Improved Steam documentation and multilingual support.
- Added Steam badges to the game library.
- Improved compatibility with Steam applications and game entries.
- Added an htop-like performance monitoring dialog accessible from the CPU icon.

* Tue Nov 24 2026 N3oRay <n3oray77@gmail.com> - 3.4.8-1
- ❤️ Support ProtonPlus
- Support: ProtonPlus and help us keep the project growing! Every contribution makes a difference.
- Added: sponsorship and supporter information.
- Added: backup save restoration with memory preservation.
- Added: a debug DXVK option.
- Added: Visual Studio support.

* Tue Nov 17 2026 N3oRay <n3oray77@gmail.com> - 3.4.7-1
- Release Proton-Autogen 3.4.7.
- Added — Nouvelles fonctionnalités.
- Improved — Améliorations et optimisations.
- Fixed — Corrections de bugs.
- Internal — Refactoring, architecture et maintenance.
- Packaging — Installateurs, Debian, AUR et Flatpak.

* Fri Nov 13 2026 N3oRay <n3oray77@gmail.com> - 3.4.6-1
- Release Proton-Autogen 3.4.6.
- Gamescope:
-   * NVIDIA Image Scaling (NIS): Added support for NVIDIA Image Scaling upscaling.
-   * Integer Scaling: Added integer-based image scaling.
-   * Stretch Scaling: Added the ability to stretch the rendered image to fit the screen.
-   * HDR Support: Added an option to enable High Dynamic Range (HDR).
-   * Adaptive Sync (VRR): Added support for Variable Refresh Rate (VRR).
-   * Custom Internal Resolution: Added the ability to set a rendering resolution independently from the display output resolution.
-   * FPS Limiter: Added a configurable frame rate limit using the -r Gamescope option.
-   * AMD FidelityFX Super Resolution (FSR): Added support for FSR upscaling.
-   * Cursor Capture: Added an option to disable --force-grab-cursor.

* Sun Nov 08 2026 N3oRay <n3oray77@gmail.com> - 3.4.5-1
- Release Proton-Autogen 3.4.5.
- Introduced a new Cute visual style and improved CSS styling.
- Replaced checkbox controls with switch buttons.
- Improved interface consistency and text background styling.
- Added variable autocompletion and an integrated search menu to Game Editor.
- Improved environment variable selection and editing.
- Added WINE_FULLSCREEN_FSR_STRENGTH.
- Added new environment variables for GE-Proton 11-12.
- Improved environment variable descriptions and documentation.
- Added Hungarian (hu) language support.
- Expanded translations for Japanese, Kurdish, Dutch, Polish, Hungarian, Vietnamese, Thai and Bulgarian.
- Updated multilingual documentation.

* Sat Oct 31 2026 N3oRay <n3oray77@gmail.com> - 3.4.4-1
- Release Proton-Autogen 3.4.4.
- Stable version

* Sat Oct 31 2026 N3oRay <n3oray77@gmail.com> - 3.4.3-1
- Release Proton-Autogen 3.4.3.

* Sat Oct 24 2026 N3oRay <n3oray77@gmail.com> - 3.4.2-1
- Release Proton-Autogen 3.4.2.
- Added a Library Menu with Jacquet – new UX menu
- Drag-and-drop of `.EXE` files directly into UX.

* Mon Oct 19 2026 N3oRay <n3oray77@gmail.com> - 3.4.1-1
- Release Proton-Autogen 3.4.1.
- Improve compatibility with GE-Proton-11-10 through additional Proton environment variables.
- Improve controller support, Wayland integration, and runtime handling.
- Improve application profiles, game imports, and system monitoring.
- Introduce a redesigned UI with modern CSS themes and improved responsiveness.
- Expand automated tests and CSS integrity checks.
- Improve localization, documentation, and installation guides.
- Remove obsolete system tray implementation.
- Improve stability, configuration handling, and code maintainability.

* Sat Oct 17 2026 N3oRay <n3oray77@gmail.com> - 3.4.0-1
- Release of Proton-Autogen 3.4.0
- Introduce a redesigned and modern UX/UI theme
- Improve visual appearance with updated CSS styles
- Add new images and updated graphical resources
- Refine the professional look and feel of the application

* Wed Oct 07 2026 N3oRay <n3oray77@gmail.com> - 3.3.9-1
- Initial RPM package for 3.3.9
