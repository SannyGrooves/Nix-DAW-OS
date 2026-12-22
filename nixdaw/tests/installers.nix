# Two very small installers for the test of the first start. Each puts one empty plug-in in place.
{ pkgs }:
pkgs.runCommand "nixdaw-test-installers"
  {
    nativeBuildInputs = [
      pkgs.nsis
      pkgs.msitools
    ];
    script = ''
      Name "Test Delay"
      OutFile "delay.exe"
      InstallDir "$PROGRAMFILES64\Common Files\VST3"
      Page directory
      Page instfiles
      Section
        SetOutPath "$INSTDIR"
        File "Test Delay.vst3"
      SectionEnd
    '';
    package = ''
      <?xml version="1.0"?>
      <Wix xmlns="http://schemas.microsoft.com/wix/2006/wi">
        <Product Id="*" Name="Test Reverb" Version="1.0.0" Language="1033" Manufacturer="DAW-OS" UpgradeCode="7a4f0e52-7f0f-4a86-a0b5-3f5a2f4c1b10">
          <Package InstallerVersion="200" Compressed="yes" InstallScope="perMachine" />
          <Media Id="1" Cabinet="x.cab" EmbedCab="yes" />
          <Directory Id="TARGETDIR" Name="SourceDir">
            <Directory Id="CommonFiles64Folder"><Directory Id="VST" Name="VST3">
              <Component Id="C" Guid="7a4f0e52-7f0f-4a86-a0b5-3f5a2f4c1b11" Win64="yes"><File Id="F" Name="Test Reverb.vst3" Source="Test Reverb.vst3" KeyPath="yes" /></Component>
            </Directory></Directory>
          </Directory>
          <Feature Id="All" Level="1"><ComponentRef Id="C" /></Feature>
        </Product>
      </Wix>
    '';
    passAsFile = [
      "script"
      "package"
    ];
  }
  ''
    printf 'MZ delay' > "Test Delay.vst3"
    printf 'MZ reverb' > "Test Reverb.vst3"
    makensis -NOCD -V2 - < "$scriptPath"
    wixl --arch x64 -o reverb.msi "$packagePath"
    mkdir $out
    cp delay.exe reverb.msi $out/
    # The same installer without anything to recognise it by: it has to wait for the person.
    printf 'MZ nobody knows this one' > $out/odd.exe
  ''
