package com.crazymotives.mixin;

import com.crazymotives.GoldenMinecart;
import com.crazymotives.block.HighSpeedRailBlock;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.world.entity.vehicle.minecart.AbstractMinecart;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfoReturnable;

/**
 * Lets <em>every</em> minecart - not just the golden one - run at 20x the
 * normal top speed while it is on a high-speed rail.
 *
 * <p>{@link GoldenMinecart} overrides {@code getMaxSpeed} itself (it applies
 * either its own 5x or the rail's 20x), so it is skipped here to avoid
 * multiplying twice.
 */
@Mixin(AbstractMinecart.class)
public abstract class AbstractMinecartSpeedMixin {

	@Inject(method = "getMaxSpeed", at = @At("RETURN"), cancellable = true)
	private void crazymotives$highSpeedRail(ServerLevel level, CallbackInfoReturnable<Double> cir) {
		AbstractMinecart cart = (AbstractMinecart) (Object) this;
		if (cart instanceof GoldenMinecart) {
			return;
		}

		if (HighSpeedRailBlock.isOnHighSpeedRail(cart, cart.level())) {
			cir.setReturnValue(cir.getReturnValue() * HighSpeedRailBlock.SPEED_MULTIPLIER);
		}
	}
}
