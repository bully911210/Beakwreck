// The effects that only solid levels use: fire with depth, the smooth trail, and real lights.
#include "Fx.h"

#include "Art.h"
#include "Components/PointLightComponent.h"
#include "ProceduralMeshComponent.h"

namespace
{
	constexpr float TrailSeconds = 0.55f;
	constexpr float TrailBreak = 420.f; // A jump this far is a new flight or a portal.
	constexpr float TrailDepth = -60.f; // Behind the bird.
	constexpr float LampFront = 210.f;
	constexpr float LampStrength = 14.f;
}

void AFx::Blaze(const FVector2D& At, const FVector2D& Velocity, float Size, float Life, const FLinearColor& Color, float Wait)
{
	// Warm colours burn as real fire. Cold ones, such as ice, keep their own.
	const FLinearColor Flame(1.f, 0.21f, 0.03f);
	const float Warm = FMath::Clamp((Color.R - Color.B * 1.6f) * 1.6f, 0.f, 0.85f);
	FParticle Fire;
	Fire.Position = At;
	Fire.Velocity = Velocity;
	Fire.Drag = 1.8f;
	Fire.Gravity = -60.f; // Hot air rises.
	Fire.Life = Life;
	Fire.Age = -Wait;
	Fire.StartSize = Fire.EndSize = Size;
	Fire.Color = FMath::Lerp(Color, Flame, Warm).CopyWithNewOpacity(1.f);
	Fire.Seed = FMath::FRand();
	Emit(EFx::Blaze, Fire);
}

void AFx::PlaceLamp(int32 Slot, const FShine& Light)
{
	const bool bOn = UArt::Get(this).IsSolid() && Light.Weight() > 0.f;
	if (!bOn && !Lamps.IsValidIndex(Slot))
	{
		return;
	}
	while (!Lamps.IsValidIndex(Slot))
	{
		UPointLightComponent* Lamp = NewObject<UPointLightComponent>(this);
		Lamp->SetMobility(EComponentMobility::Movable);
		Lamp->SetupAttachment(RootComponent);
		Lamp->bUseInverseSquaredFalloff = false;
		Lamp->LightFalloffExponent = 2.5f;
		Lamp->SourceRadius = 40.f;
		Lamp->RegisterComponent();
		Lamps.Add(Lamp);
	}
	UPointLightComponent* Lamp = Lamps[Slot];
	Lamp->SetVisibility(bOn);
	if (bOn)
	{
		Lamp->SetRelativeLocation(FVector(Light.At.X, LampFront, Light.At.Y));
		Lamp->SetAttenuationRadius(Light.Radius * 1.2f);
		Lamp->SetIntensity(LampStrength * Light.Power() * Light.Color.GetMax());
		Lamp->SetLightColor(Light.Color / FMath::Max(Light.Color.GetMax(), 0.01f));
	}
}

void AFx::Trail(const FVector2D& At, const FLinearColor& Color, float Width)
{
	const bool bStart = TrailSpots.IsEmpty() || FVector2D::Distance(TrailSpots.Last().At, At) > TrailBreak;
	if (bStart || FVector2D::Distance(TrailSpots.Last().At, At) > 4.f)
	{
		TrailSpots.Add({ At, Color, Width, 0.f, bStart });
	}
}

void AFx::RenderTrail(float DeltaSeconds)
{
	for (FTrailSpot& Spot : TrailSpots)
	{
		Spot.Age += DeltaSeconds;
	}
	const int32 Old = TrailSpots.IndexOfByPredicate([](const FTrailSpot& Spot) { return Spot.Age < TrailSeconds; });
	TrailSpots.RemoveAt(0, Old == INDEX_NONE ? TrailSpots.Num() : Old);
	if (TrailSpots.Num() < 2)
	{
		if (TrailMesh)
		{
			TrailMesh->ClearAllMeshSections();
		}
		return;
	}
	if (!TrailMesh)
	{
		TrailMesh = NewObject<UProceduralMeshComponent>(this);
		TrailMesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		TrailMesh->SetCastShadow(false);
		TrailMesh->SetTranslucentSortPriority(Layer::Bird - 1);
		TrailMesh->SetupAttachment(RootComponent);
		TrailMesh->RegisterComponent();
	}
	TArray<FVector> Points;
	TArray<FVector2D> Uvs;
	TArray<FLinearColor> Colors;
	TArray<int32> Corners;
	float Along = 0.f;
	for (int32 i = 0; i < TrailSpots.Num(); ++i)
	{
		const FTrailSpot& Spot = TrailSpots[i];
		const bool bFirst = i == 0 || Spot.bStart, bLast = i + 1 == TrailSpots.Num() || TrailSpots[i + 1].bStart;
		const FVector2D From = bFirst ? Spot.At : TrailSpots[i - 1].At, To = bLast ? Spot.At : TrailSpots[i + 1].At;
		const FVector2D Side = (To - From).GetSafeNormal().GetRotated(90.f);
		const float Fresh = 1.f - Spot.Age / TrailSeconds;
		const float Half = Spot.Width * 0.5f * FMath::Pow(Fresh, 0.7f);
		Along += float((Spot.At - From).Size()) / 160.f;
		for (const float Edge : { 1.f, -1.f })
		{
			const FVector2D P = Spot.At + Side * Half * Edge;
			Points.Emplace(P.X, TrailDepth, P.Y);
			Uvs.Emplace(Along, Edge * 0.5f + 0.5f);
			Colors.Add(Spot.Color.CopyWithNewOpacity(0.8f * Fresh));
		}
		if (!bFirst)
		{
			const int32 B = Points.Num() - 4;
			Corners.Append({ B, B + 1, B + 2, B + 1, B + 3, B + 2 });
		}
	}
	TrailMesh->CreateMeshSection_LinearColor(0, Points, Corners, {}, Uvs, Colors, {}, false);
	TrailMesh->SetMaterial(0, UArt::Get(this).RibbonMaterial);
}
