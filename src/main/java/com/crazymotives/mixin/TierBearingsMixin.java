package com.crazymotives.mixin;

import com.crazymotives.speed.TieredMinecart;
import net.minecraft.world.entity.vehicle.minecart.AbstractMinecart;
import net.minecraft.world.entity.vehicle.minecart.NewMinecartBehavior;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfoReturnable;

/**
 * Per-tier rolling drag - the reason upgraded carts were pointless on ordinary track.
 *
 * <p>Vanilla applies a powered rail's +0.06 boost AT MOST ONCE PER TICK (TrackIteration
 * .hasBoosted), so a cart settles at {@code 0.06 / (1 - slowdown)} = 2.4 blocks/tick no
 * matter how many powered rails or how high its speed cap is. Raising a cart's ceiling
 * therefore did nothing: diamond, netherite and golden all crawled to the same 2.4.
 *
 * <p>Better carts get better bearings instead: drag is chosen so each tier's terminal
 * speed lands on its own ceiling. Measured on tools/minecart_sim.py.
 */
@Mixin(NewMinecartBehavior.class)
public abstract class TierBearingsMixin {

	@Inject(method = "getSlowdownFactor", at = @At("RETURN"), cancellable = true)
	private void crazymotives$tierBearings(CallbackInfoReturnable<Double> cir) {
		AbstractMinecart cart = ((MinecartBehaviorAccessor) this).crazymotives$minecart();
		if (!(cart instanceof TieredMinecart tiered)) {
			return;
		}
		double ceiling = tiered.maxBlocksPerTick();
		if (!Double.isFinite(ceiling) || ceiling <= 0.0) {
			return;
		}
		// terminal = boost / (1 - slowdown)  ->  slowdown = 1 - boost / ceiling
		double slowdown = 1.0 - (0.06 / ceiling);
		double vanilla = cir.getReturnValueD();
		if (slowdown > vanilla) {                       // never make a cart draggier than vanilla
			cir.setReturnValue(Math.min(slowdown, 0.999));
		}
	}
}
