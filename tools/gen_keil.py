"""Generate the three Keil uVision projects (keil/<name>/<name>.uvprojx).
Targets: Debug and Release for the real board (STM32F103VB), Proteus for the simulation (STM32F103R6).
Run again after adding or removing source files."""
import os
import pathlib
from xml.sax.saxutils import escape

ROOT = pathlib.Path(__file__).resolve().parent.parent
NODES = {"control": "fsd_control", "measure": "fsd_measure", "hmi": "fsd_hmi"}
IROM = 0x1F000  # the last 4 KB hold the control MCU configuration


def target(node, name, conf):
    release = conf != "Debug"
    sim = conf == "Proteus"
    dev = "STM32F103R6" if sim else "STM32F103VB"
    ram, rom = (0x2800, 0x8000) if sim else (0x5000, 0x20000)
    irom = rom if sim else IROM
    defs = "STM32F103xB,SIM_PROTEUS,BOARD_HW_CONFIRMED=1" if sim else "STM32F103xB"
    out = name + "_proteus" if sim else name
    inc = ["common", "drivers/fsd", "drivers/cmsis", f"{node}/core", f"{node}/target"]
    groups = {
        "Application": sorted((ROOT / node / "core").glob("*.c")) + [ROOT / node / "target/main.c"],
        "Common": sorted((ROOT / "common").glob("*.c")),
        "Drivers": sorted((ROOT / "drivers/fsd").glob("*.c")) + [ROOT / "drivers/cmsis/startup_stm32f103xb.s"],
    }
    rel = lambda p: os.path.relpath(p, ROOT / "keil" / name).replace("/", "\\")
    gx = ""
    for g, files in groups.items():
        gx += f"        <Group>\n          <GroupName>{g}</GroupName>\n          <Files>\n"
        for f in files:
            gx += (f"            <File>\n              <FileName>{f.name}</FileName>\n"
                   f"              <FileType>{2 if f.suffix == '.s' else 1}</FileType>\n"
                   f"              <FilePath>{escape(rel(f))}</FilePath>\n            </File>\n")
        gx += "          </Files>\n        </Group>\n"
    paths = ";".join(rel(ROOT / i) for i in inc)

    def mem(tag, typ, start, size):
        return (f"                <{tag}>\n                  <Type>{typ}</Type>\n"
                f"                  <StartAddress>0x{start:x}</StartAddress>\n                  <Size>0x{size:x}</Size>\n                </{tag}>\n")

    ocm = "".join(mem(f"Ocm{i}", 0, 0, 0) for i in range(1, 7)) + mem("IRAM", 0, 0x20000000, ram) + \
        mem("IROM", 1, 0x8000000, rom) + mem("XRAM", 0, 0, 0) + \
        "".join(mem(f"OCR_RVCT{i}", 1, 0x8000000 if i == 4 else 0, irom if i == 4 else 0) for i in range(1, 9)) + \
        mem("OCR_RVCT9", 0, 0x20000000, ram) + mem("OCR_RVCT10", 0, 0, 0)
    return f"""    <Target>
      <TargetName>{conf}</TargetName>
      <ToolsetNumber>0x4</ToolsetNumber>
      <ToolsetName>ARM-ADS</ToolsetName>
      <uAC6>0</uAC6>
      <TargetOption>
        <TargetCommonOption>
          <Device>{dev}</Device>
          <Vendor>STMicroelectronics</Vendor>
          <PackID>Keil.STM32F1xx_DFP.2.3.0</PackID>
          <PackURL>http://www.keil.com/pack/</PackURL>
          <Cpu>IRAM(0x20000000,0x{ram:08X}) IROM(0x08000000,0x{rom:08X}) CPUTYPE("Cortex-M3") CLOCK(8000000) ELITTLE</Cpu>
          <FlashDriverDll>UL2CM3(-S0 -C0 -P0 -FD20000000 -FC1000 -FN1 -FF0STM32F10x_128 -FS08000000 -FL020000 -FP0($$Device:{dev}$Flash\\STM32F10x_128.FLM))</FlashDriverDll>
          <DeviceId>0</DeviceId>
          <SFDFile>$$Device:{dev}$SVD\\STM32F103xx.svd</SFDFile>
          <TargetStatus><Error>0</Error><ExitCodeStop>0</ExitCodeStop><ButtonStop>0</ButtonStop><NotGenerated>0</NotGenerated><InvalidFlash>1</InvalidFlash></TargetStatus>
          <OutputDirectory>.\\Objects\\{conf}\\</OutputDirectory>
          <OutputName>{out}</OutputName>
          <CreateExecutable>1</CreateExecutable>
          <CreateLib>0</CreateLib>
          <CreateHexFile>1</CreateHexFile>
          <DebugInformation>1</DebugInformation>
          <BrowseInformation>1</BrowseInformation>
          <ListingPath>.\\Listings\\{conf}\\</ListingPath>
          <HexFormatSelection>1</HexFormatSelection>
          <SelectedForBatchBuild>1</SelectedForBatchBuild>
        </TargetCommonOption>
        <CommonProperty><AlwaysBuild>0</AlwaysBuild><IncludeInBuild>1</IncludeInBuild></CommonProperty>
        <DllOption>
          <SimDllName>SARMCM3.DLL</SimDllName><SimDllArguments></SimDllArguments>
          <SimDlgDll>DCM.DLL</SimDlgDll><SimDlgDllArguments>-pCM3</SimDlgDllArguments>
          <TargetDllName>SARMCM3.DLL</TargetDllName><TargetDllArguments></TargetDllArguments>
          <TargetDlgDll>TCM.DLL</TargetDlgDll><TargetDlgDllArguments>-pCM3</TargetDlgDllArguments>
        </DllOption>
        <DebugOption><OPTHX><HexSelection>1</HexSelection><Oh166RecLen>16</Oh166RecLen></OPTHX></DebugOption>
        <Utilities>
          <Flash1><UseTargetDll>1</UseTargetDll><UseExternalTool>0</UseExternalTool><RunIndependent>0</RunIndependent><UpdateFlashBeforeDebugging>1</UpdateFlashBeforeDebugging><Capability>1</Capability><DriverSelection>4096</DriverSelection></Flash1>
          <bUseTDR>1</bUseTDR>
          <Flash2>BIN\\UL2CM3.DLL</Flash2>
        </Utilities>
        <TargetArmAds>
          <ArmAdsMisc>
            <GenerateListings>0</GenerateListings>
            <AdsALst>1</AdsALst><AdsACrf>1</AdsACrf><AdsLmap>1</AdsLmap><AdsLcgr>1</AdsLcgr><AdsLsym>1</AdsLsym><AdsLszi>1</AdsLszi><AdsLtoi>1</AdsLtoi><AdsLsun>1</AdsLsun><AdsLven>1</AdsLven><AdsLsxf>1</AdsLsxf>
            <AdsCpuType>"Cortex-M3"</AdsCpuType>
            <RvdsVP>0</RvdsVP>
            <hadIROM>1</hadIROM><hadIRAM>1</hadIRAM>
            <OptFeed>0</OptFeed><EndSel>0</EndSel>
            <StupSel>8</StupSel>
            <useUlib>1</useUlib>
            <Im1Chk>0</Im1Chk><Im2Chk>0</Im2Chk>
            <Ir1Chk>1</Ir1Chk>
            <Ra1Chk>0</Ra1Chk>
            <Ra9Chk>0</Ra9Chk>
            <Im9Chk>1</Im9Chk>
            <OnChipMemories>
{ocm}            </OnChipMemories>
          </ArmAdsMisc>
          <Cads>
            <interw>1</interw>
            <Optim>{4 if release else 2}</Optim>
            <oTime>0</oTime>
            <SplitLS>0</SplitLS>
            <OneElfS>1</OneElfS>
            <Strict>0</Strict>
            <EnumInt>0</EnumInt>
            <PlainCh>0</PlainCh>
            <wLevel>2</wLevel>
            <uThumb>0</uThumb>
            <uSurpInc>0</uSurpInc>
            <uC99>1</uC99>
            <VariousControls>
              <MiscControls></MiscControls>
              <Define>{defs}</Define>
              <Undefine></Undefine>
              <IncludePath>{paths}</IncludePath>
            </VariousControls>
          </Cads>
          <Aads>
            <interw>1</interw>
            <VariousControls><MiscControls></MiscControls><Define></Define><Undefine></Undefine><IncludePath></IncludePath></VariousControls>
          </Aads>
          <LDads>
            <umfTarg>1</umfTarg>
            <noStLib>0</noStLib>
            <RepFail>1</RepFail>
            <TextAddressRange>0x08000000</TextAddressRange>
            <DataAddressRange>0x20000000</DataAddressRange>
            <ScatterFile></ScatterFile>
            <Misc></Misc>
          </LDads>
        </TargetArmAds>
      </TargetOption>
      <Groups>
{gx}      </Groups>
    </Target>
"""


for node, name in NODES.items():
    xml = ('<?xml version="1.0" encoding="UTF-8" standalone="no" ?>\n'
           '<Project xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance" xsi:noNamespaceSchemaLocation="project_projx.xsd">\n'
           "  <SchemaVersion>2.1</SchemaVersion>\n  <Header>### uVision Project, (C) Keil Software</Header>\n  <Targets>\n"
           + "".join(target(node, name, c) for c in ("Debug", "Release", "Proteus")) + "  </Targets>\n</Project>\n")
    d = ROOT / "keil" / name
    d.mkdir(parents=True, exist_ok=True)
    (d / f"{name}.uvprojx").write_text(xml, encoding="utf-8", newline="\r\n")
