// The parts of the stage that only solid levels use: real light and shadow, the meadow, and rubble.
#include "Stage.h"

#include "Art.h"
#include "FlapTouch.h"
#include "Camera/CameraActor.h"
#include "Camera/CameraComponent.h"
#include "Components/BoxComponent.h"
#include "Components/DirectionalLightComponent.h"
#include "Components/SkyLightComponent.h"
#include "Engine/TextureCube.h"
#include "HAL/IConsoleManager.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Pieces.h"
#include "Rubble.h"

namespace
{
	// The meadow runs from just in front of the action back to the painted hills.
	constexpr float MeadowFront = 160.f, MeadowBack = -3980.f, MeadowWide = 24000.f;
	constexpr float FloorDeep = 200.f, SolidFloorDeep = 2400.f;
	constexpr float SolidDetail = 70.f; // Percent. The smoothing over time builds the full picture from it.
	constexpr int32 NoSmoothing = 0, SmoothOverTime = 4; // r.AntiAliasingMethod

	FLinearColor SolidColour(const FString& Hex) { return Hex.IsEmpty() ? FLinearColor::White : FLinearColor(FColor::FromHex(Hex)); }

	void SetConsole(const TCHAR* Name, float Value)
	{
		if (IConsoleVariable* Setting = IConsoleManager::Get().FindConsoleVariable(Name))
		{
			Setting->Set(Value, ECVF_SetByCode);
		}
	}

	UDirectionalLightComponent* AddSun(AActor* Owner, const FVector& Way, const FLinearColor& Colour, float Strength, bool bShadow)
	{
		UDirectionalLightComponent* Light = NewObject<UDirectionalLightComponent>(Owner);
		Light->SetMobility(EComponentMobility::Movable);
		Light->SetupAttachment(Owner->GetRootComponent());
		Light->SetCastShadows(bShadow);
		Light->SetIntensity(Strength);
		Light->SetLightColor(Colour);
		Light->RegisterComponent();
		Light->SetWorldRotation(Way.Rotation());
		return Light;
	}
}

void AStage::SetSolid(const FLevelDef& Level, bool bOn)
{
	for (AActor* Pile : Rubble)
	{
		if (IsValid(Pile))
		{
			Pile->Destroy();
		}
	}
	Rubble.Reset();
	UArt& Art = UArt::Get(this);
	Art.SetSolid(bOn && !FlapTouch::IsOn()); // Phones keep the flat pictures. Real light is too heavy for them.
	const bool bWasSolid = bSolid;
	bSolid = Art.IsSolid();
	SetConsole(TEXT("r.AntiAliasingMethod"), bSolid ? SmoothOverTime : NoSmoothing);
	if (bSolid != bWasSolid)
	{
		static float FlatDetail = 100.f; // What the flat levels had, which can differ per device.
		if (const IConsoleVariable* Detail = bSolid ? IConsoleManager::Get().FindConsoleVariable(TEXT("r.ScreenPercentage")) : nullptr)
		{
			FlatDetail = Detail->GetFloat();
		}
		SetConsole(TEXT("r.ScreenPercentage"), bSolid ? SolidDetail : FlatDetail);
	}
	if (!bSolid)
	{
		Swing(0.f, 0.f, 0.f, true); // Story scenes and flat levels must not keep the angle of the level before them.
	}
	FPostProcessSettings& Look = Camera->GetCameraComponent()->PostProcessSettings;
	Look.bOverride_DynamicGlobalIlluminationMethod = Look.bOverride_ReflectionMethod = true;
	Look.DynamicGlobalIlluminationMethod = bSolid ? EDynamicGlobalIlluminationMethod::Lumen : EDynamicGlobalIlluminationMethod::None;
	Look.ReflectionMethod = bSolid ? EReflectionMethod::Lumen : EReflectionMethod::None;
	Look.bOverride_AmbientOcclusionIntensity = true;
	Look.AmbientOcclusionIntensity = bSolid ? 0.7f : 0.f;
	CastChecked<UBoxComponent>(RootComponent)->SetBoxExtent(FVector(12000.f, bSolid ? SolidFloorDeep : FloorDeep, 500.f));
	if (bSolid && !Sun)
	{
		Sun = AddSun(this, FVector(0.62f, -0.62f, -0.85f), FLinearColor(1.f, 0.90f, 0.76f), 4.6f, true);
		Sun->SetForwardShadingPriority(1);
		Rim = AddSun(this, FVector(-0.7f, 0.75f, -0.35f), FLinearColor(1.f, 0.72f, 0.55f), 2.4f, false);
		SkyLight = NewObject<USkyLightComponent>(this);
		SkyLight->SetMobility(EComponentMobility::Movable);
		SkyLight->SourceType = SLS_SpecifiedCubemap;
		SkyLight->Cubemap = LoadObject<UTextureCube>(nullptr, TEXT("/Game/Solid/sky_ambient.sky_ambient"));
		SkyLight->SetupAttachment(RootComponent);
		SkyLight->SetIntensity(1.f);
		SkyLight->RegisterComponent();
	}
	if (Sun)
	{
		Sun->SetVisibility(bSolid);
		Rim->SetVisibility(bSolid);
		SkyLight->SetVisibility(bSolid);
	}
	if (Meadow)
	{
		Meadow->SetVisibility(bSolid);
	}
	if (bSolid)
	{
		LayMeadow(Level.Look);
	}
	else
	{
		ShowScenery(false, FLinearColor::White, FLinearColor::White);
	}
}

void AStage::LayMeadow(const FLookDef& Look)
{
	UArt& Art = UArt::Get(this);
	if (!Meadow)
	{
		Meadow = NewObject<UStaticMeshComponent>(this);
		Meadow->SetMobility(EComponentMobility::Movable);
		Meadow->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		Meadow->SetStaticMesh(Art.Plane);
		Meadow->SetupAttachment(RootComponent);
		Meadow->RegisterComponent();
		Meadow->SetWorldLocationAndRotation(FVector(1000.f, (MeadowFront + MeadowBack) * 0.5f, 0.f), FRotator::ZeroRotator);
		Meadow->SetWorldScale3D(FVector(MeadowWide, MeadowFront - MeadowBack, 100.f) / 100.f);
		Meadow->CreateDynamicMaterialInstance(0, Art.TurfMaterial);
	}
	const FLinearColor Air = SolidColour(World.Dust), Tint = SolidColour(Look.GroundTint);
	if (UMaterialInstanceDynamic* Paint = Cast<UMaterialInstanceDynamic>(Meadow->GetMaterial(0)))
	{
		Paint->SetVectorParameterValue(TEXT("Dust"), Air);
		Paint->SetVectorParameterValue(TEXT("Tint"), Tint);
	}
	ShowScenery(true, Tint, Air);
	if (!Scenery.IsEmpty())
	{
		return;
	}
	// Rows of flowers and grass, one behind the other, so the meadow has depth when the camera moves.
	const FVector2D Row(2800.f, 128.f);
	int32 Count = 0;
	for (const float Depth : { 130.f, 230.f, 350.f, 500.f, 690.f, 920.f, 1200.f, 1540.f, 1900.f })
	{
		const float Shift = FMath::Fmod(++Count * 977.f, float(Row.X));
		for (int32 i = -3; i <= 3; ++i)
		{
			USprite* Plants = Paint(TEXT("plants_meadow"), FVector2D(Row.X * i + Shift, Row.Y * 0.5f - 17.f), Depth, Row, Layer::Behind, (i + Count) % 2 ? -1.f : 1.f);
			Plants->Tint(FMath::Lerp(Tint, Air, 0.4f * Depth / 1900.f).CopyWithNewOpacity(1.f));
			Plants->Set(TEXT("Sway"), 5.f);
		}
	}
}

void AStage::Swing(float Degrees, float Above, float Speed, bool bJump)
{
	Wanted.Turn = bSolid ? Degrees : 0.f;
	Wanted.Tilt = bSolid ? Above : 0.f;
	TurnGlide = Speed;
	if (bJump || !bSolid)
	{
		Seen.Turn = Wanted.Turn;
		Seen.Tilt = Wanted.Tilt;
	}
}

void AStage::Crumble(const ABlock& Block, const FVector2D& Push)
{
	if (!bSolid || !Block.Picture || !Block.Picture->IsSolid())
	{
		return;
	}
	ARubble* Pile = GetWorld()->SpawnActor<ARubble>();
	Pile->Break(*Block.Picture, FVector(Push.X, 0.f, Push.Y));
	Rubble.Add(Pile);
}
