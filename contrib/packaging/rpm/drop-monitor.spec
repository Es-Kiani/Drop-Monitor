Name:           drop-monitor
Version:        0.1.0
Release:        1%{?dist}
Summary:        Minimal edge-docked system resource popup panel

License:        MIT
URL:            https://github.com/drop-monitor/drop-monitor
Source0:        %{name}-%{version}.tar.gz

BuildArch:      noarch
BuildRequires:  python3-devel
BuildRequires:  python3-setuptools
BuildRequires:  python3-wheel

Requires:       python3
Requires:       python3-gobject
Requires:       python3-psutil
Requires:       gtk3
Requires:       libX11

%description
Drop-Monitor sits on the right edge of the screen as a thin handle and
slides out a dark popup panel on hover, showing live CPU, RAM, GPU,
network and disk metrics.

%prep
%autosetup

%build
%py3_build

%install
%py3_install

install -Dm644 contrib/desktop/drop-monitor.desktop \
  %{buildroot}%{_datadir}/applications/drop-monitor.desktop
install -Dm644 LICENSE \
  %{buildroot}%{_datadir}/licenses/%{name}/LICENSE

%files
%license LICENSE
%doc README.md
%{python3_sitelib}/sysmon_panel/
%{_bindir}/drop-monitor
%{_datadir}/applications/drop-monitor.desktop

%changelog
* Sun Dec 20 2026 Drop-Monitor contributors - 0.1.0-1
- Initial package
