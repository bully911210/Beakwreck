// The land behind a solid meadow: trees, a mill, a fence, grass and flowers, all real shapes that take real light.
#include "Stage.h"

#include "Components/InstancedStaticMeshComponent.h"
#include "Components/PointLightComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "Materials/MaterialInstanceDynamic.h"

namespace
{
	struct FPlace { const TCHAR* Shape; float X, Behind, Turn, Size; };

	/** Behind is how far beyond the action a shape stands. The big ones stand clear of the towers, so the villains stay easy to see. */
	const FPlace Places[] = {
		{ TEXT("mill"), 560.f, 1650.f, 8.f, 1.12f },
		{ TEXT("tree_old"), -560.f, 1450.f, 20.f, 1.f },
		{ TEXT("lantern"), 1040.f, 840.f, 6.f, 1.f },
		{ TEXT("arch"), 2380.f, 2250.f, -14.f, 1.25f },
		{ TEXT("tree_tall"), 3650.f, 1500.f, 70.f, 1.15f },
		{ TEXT("tree_gold"), 1720.f, 2450.f, 0.f, 1.1f },
		{ TEXT("tree_tall"), -1500.f, 1900.f, 160.f, 1.2f },
		{ TEXT("bush_a"), 1010.f, 1240.f, 0.f, 1.2f }, { TEXT("bush_b"), 130.f, 1330.f, 60.f, 1.5f }, { TEXT("bush_a"), -330.f, 760.f, 140.f, 1.f },
		{ TEXT("bush_b"), 2050.f, 1150.f, 200.f, 1.3f }, { TEXT("bush_a"), 2900.f, 1300.f, 250.f, 1.5f }, { TEXT("bush_b"), 3300.f, 900.f, 20.f, 1.2f },
		{ TEXT("rock_a"), 760.f, 820.f, 30.f, 1.1f }, { TEXT("rock_a"), 1950.f, 760.f, 120.f, 0.8f }, { TEXT("rock_a"), 2750.f, 1050.f, 210.f, 1.6f }, { TEXT("rock_a"), -120.f, 1050.f, 80.f, 1.3f },
		{ TEXT("hill"), -1700.f, 3300.f, 0.f, 1.5f }, { TEXT("hill"), 900.f, 3750.f, 90.f, 1.7f }, { TEXT("hill"), 3300.f, 3500.f, 200.f, 1.6f }, { TEXT("hill"), 5600.f, 3300.f, 40.f, 1.8f },
	};

	const FString SceneryFolder = TEXT("/Game/Solid/Scenery/");
	const FVector WheelSpot(175.f, 335.f, 175.f); // On the mill, from build_scenery.py.
	const FVector LampSpot(160.f, 0.f, 305.f); // On the lantern.
	constexpr float WheelSpeed = -16.f, FenceStep = 318.f, SceneryLeft = -1500.f, SceneryRight = 4800.f;

	UStaticMesh* SceneryShape(const TCHAR* Name) { return LoadObject<UStaticMesh>(nullptr, *(SceneryFolder + Name + TEXT(".") + Name)); }

	void SceneryLook(UStaticMeshComponent& Shape, float Sway)
	{
		for (const FName& Slot : Shape.GetMaterialSlotNames())
		{
			UMaterialInstanceDynamic* Look = Shape.CreateDynamicMaterialInstance(Shape.GetMaterialIndex(Slot));
			if (!Look)
			{
				continue;
			}
			const FString Kind = Slot.ToString();
			Look->SetScalarParameterValue(TEXT("Sway"), Kind.StartsWith(TEXT("leaf")) ? Sway : 0.f);
			Look->SetScalarParameterValue(TEXT("Glow"), Kind.StartsWith(TEXT("glow")) ? 2.2f : 0.f);
			Look->SetScalarParameterValue(TEXT("Fill"), Kind.StartsWith(TEXT("leaf")) ? 0.16f : 0.05f);
			Look->SetScalarParameterValue(TEXT("Wet"), Kind.StartsWith(TEXT("water")) ? 1.f : 0.f);
			Look->SetScalarParameterValue(TEXT("Rough"), Kind.StartsWith(TEXT("water")) ? 0.12f : 0.8f);
		}
	}
}

UStaticMeshComponent* AStage::AddScenery(UStaticMeshComponent* Shape, const TCHAR* Name, float Sway, bool bShadow)
{
	Shape->SetMobility(EComponentMobility::Movable);
	Shape->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	Shape->SetStaticMesh(SceneryShape(Name));
	Shape->SetCastShadow(bShadow);
	Shape->ShadowCacheInvalidationBehavior = EShadowCacheInvalidationBehavior::Rigid; // Swaying leaves keep their shadow, which saves much time.
	Shape->bAffectDistanceFieldLighting = false;
	Shape->SetAffectDynamicIndirectLighting(bShadow);
	Shape->SetupAttachment(RootComponent);
	Shape->RegisterComponent();
	SceneryLook(*Shape, Sway);
	Scenery.Add(Shape);
	return Shape;
}

void AStage::PlantScenery()
{
	if (!SceneryShape(TEXT("mill")))
	{
		return; // The painting stays when the shapes are missing.
	}
	const auto Stand = [this](const TCHAR* Name, const FVector& At, float Turn, float Size, float Sway)
	{
		UStaticMeshComponent* Shape = AddScenery(NewObject<UStaticMeshComponent>(this), Name, Sway, true);
		Shape->SetWorldLocationAndRotation(At, FRotator(0.f, Turn, 0.f));
		Shape->SetWorldScale3D(FVector(Size));
		return Shape;
	};
	for (const FPlace& P : Places)
	{
		const FString Name = P.Shape;
		UStaticMeshComponent* Shape = Stand(P.Shape, FVector(P.X, -P.Behind, 0.f), P.Turn, P.Size, Name == TEXT("hill") ? 0.f : 4.f);
		if (Name == TEXT("mill"))
		{
			Wheel = Stand(TEXT("mill_wheel"), Shape->GetComponentTransform().TransformPosition(WheelSpot), P.Turn, P.Size, 0.f);
		}
		else if (Name == TEXT("lantern"))
		{
			Lamp = NewObject<UPointLightComponent>(this);
			Lamp->SetMobility(EComponentMobility::Movable);
			Lamp->SetupAttachment(RootComponent);
			Lamp->SetCastShadows(false);
			Lamp->SetIntensityUnits(ELightUnits::Candelas);
			Lamp->SetIntensity(28.f);
			Lamp->SetAttenuationRadius(900.f);
			Lamp->SetLightColor(FLinearColor(1.f, 0.62f, 0.26f));
			Lamp->RegisterComponent();
			Lamp->SetWorldLocation(Shape->GetComponentTransform().TransformPosition(LampSpot) + FVector(0.f, 60.f, 0.f));
		}
	}
	// The fence follows the lie of the land.
	const auto FenceAt = [](float X) { return FVector(X, -1000.f - 130.f * FMath::Sin(X * 0.0011f + 0.6f), 0.f); };
	for (float X = SceneryLeft; X < SceneryRight; X += FenceStep)
	{
		const FVector From = FenceAt(X);
		Stand(TEXT("fence"), From, (FenceAt(X + FenceStep) - From).Rotation().Yaw, 1.05f, 0.f);
	}
	ScatterPlants();
}

void AStage::ScatterPlants()
{
	FRandomStream Dice(2026);
	struct FKind { const TCHAR* Shape; int32 Count; float Near, Far, Small, Big, Sway; bool bShadow; };
	const FKind Kinds[] = {
		{ TEXT("grass_a"), 5200, 85.f, 2300.f, 0.8f, 1.5f, 5.f, false }, { TEXT("grass_b"), 2600, 110.f, 2700.f, 0.8f, 1.5f, 6.f, false },
		{ TEXT("daisies"), 1100, 95.f, 1900.f, 0.8f, 1.25f, 5.f, false }, { TEXT("bells"), 700, 95.f, 1900.f, 0.8f, 1.3f, 5.f, false }, { TEXT("foxgloves"), 420, 260.f, 2100.f, 1.1f, 1.9f, 5.f, false },
		{ TEXT("tree_old"), 7, 3000.f, 3900.f, 0.45f, 0.7f, 0.f, true }, { TEXT("tree_tall"), 15, 2700.f, 3900.f, 0.4f, 0.8f, 0.f, true }, { TEXT("tree_gold"), 8, 2700.f, 3800.f, 0.45f, 0.8f, 0.f, true },
		{ TEXT("bush_b"), 60, 1900.f, 3700.f, 1.1f, 2.4f, 0.f, true },
	};
	for (const FKind& Kind : Kinds)
	{
		UInstancedStaticMeshComponent* Many = NewObject<UInstancedStaticMeshComponent>(this);
		AddScenery(Many, Kind.Shape, Kind.Sway, Kind.bShadow);
		TArray<FTransform> Spots;
		Spots.Reserve(Kind.Count);
		for (int32 i = 0; i < Kind.Count; ++i)
		{
			const float Behind = FMath::Lerp(Kind.Near, Kind.Far, FMath::Pow(Dice.FRand(), Kind.bShadow ? 1.f : 1.5f)); // Thicker in front.
			const FVector At(Dice.FRandRange(SceneryLeft - Behind * 0.3f, SceneryRight + Behind * 0.6f), -Behind, 0.f);
			Spots.Add(FTransform(FRotator(0.f, Dice.FRandRange(0.f, 360.f), 0.f), At, FVector(Dice.FRandRange(Kind.Small, Kind.Big))));
		}
		Many->AddInstances(Spots, false, true);
	}
}

void AStage::ShowScenery(bool bShow, const FLinearColor& Tint, const FLinearColor& Air)
{
	if (bShow && Scenery.IsEmpty())
	{
		PlantScenery();
	}
	for (UStaticMeshComponent* Shape : Scenery)
	{
		Shape->SetVisibility(bShow);
		for (int32 i = 0; bShow && i < Shape->GetNumMaterials(); ++i)
		{
			if (UMaterialInstanceDynamic* Look = Cast<UMaterialInstanceDynamic>(Shape->GetMaterial(i)))
			{
				Look->SetVectorParameterValue(TEXT("Tint"), Tint);
				Look->SetVectorParameterValue(TEXT("Dust"), Air);
			}
		}
	}
	if (Lamp)
	{
		Lamp->SetVisibility(bShow);
	}
}

void AStage::TurnWheel()
{
	if (bSolid && Wheel)
	{
		Wheel->SetWorldRotation(FRotator(0.f, Places[0].Turn, 0.f).Quaternion() * FRotator(FMath::Fmod(Clock * WheelSpeed, 360.f), 0.f, 0.f).Quaternion());
	}
}
